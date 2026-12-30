# src/rhosocial/activerecord/query/cte_query.py
"""CTEQuery implementation."""

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Union

from ..backend.base import AsyncStorageBackend, StorageBackend
from ..backend.dialect.exceptions import UnsupportedFeatureError
from ..backend.expression import AllColumnsWildcard, bases, statements
from ..backend.expression.objects import Table
from ..backend.expression.sources import CTEClause, NamedRelationRef, WithStatement
from ..interface import (
    IAsyncCTEQuery,
    IAsyncQuery,
    IAsyncSetOperationQuery,
    ICTEQuery,
    IQuery,
    ISetOperationQuery,
)
from .aggregate import AggregateQueryMixin, AsyncAggregateQueryMixin
from .base import BaseQueryMixin
from .join import JoinQueryMixin
from .range import RangeQueryMixin
from .set_operation import SetOperationQuery
from .utils import convert_qmark_placeholder

if TYPE_CHECKING:  # pragma: no cover
    from .set_operation import AsyncSetOperationQuery


class CTEQuery(
    AggregateQueryMixin,
    BaseQueryMixin,
    JoinQueryMixin,
    RangeQueryMixin,
    ICTEQuery,
    ISetOperationQuery,
):
    """CTEQuery implementation for Common Table Expression queries.

    This class supports two types of aggregation:
    1. Simple aggregation: Functions like count/avg/min/max/sum that return scalar values when
       used at the end of a method chain
    2. Complex aggregation: Queries using .aggregate() method for more complex aggregations

    CTEQuery results are always returned as dictionaries since CTEs are temporary result sets,
    not model instances. This makes it ideal for complex analytical queries and reporting.

    Important differences from ActiveQuery:
    - Does not require a model_class parameter in __init__ as CTEs are temporary
      result sets, not tied to specific model schemas
    - to_sql() method has different implementation logic compared to BaseQueryMixin,
      specifically handling WITH clause construction
    - Results are always dictionaries, no model instantiation occurs

    When constructing queries that include wildcards (SELECT *), the system
    automatically uses AllColumnsWildcard instead of Parameter("*") to avoid
    treating the wildcard as a parameter value. This ensures correct SQL generation.
    """

    # region Instance Attributes
    _ctes: List[CTEClause]
    _main_cte_name: Optional[str]
    _recursive: bool
    # endregion

    def __init__(self, backend: StorageBackend):
        """Initialize CTE Query.

        Args:
            backend: The storage backend to use for this query
        """
        # Check that the backend is NOT an async backend (sync version should not use async backend)
        if isinstance(backend, AsyncStorageBackend):
            raise TypeError(
                f"CTEQuery requires a synchronous StorageBackend, got {type(backend).__name__}"
            )

        # Check that the backend's dialect supports CTEs
        dialect = backend.dialect
        if not dialect.supports_basic_cte():
            raise UnsupportedFeatureError(
                dialect.name,
                "CTE (Common Table Expressions)",
                "This backend does not support CTE queries. "
                "Check dialect.supports_basic_cte() before building a CTEQuery.",
            )

        super().__init__(backend)  # Initialize BaseQueryMixin with backend
        self._backend = backend
        self._ctes = []
        self._main_cte_name = None
        self._recursive = False

        # Initialize attributes from BaseQueryMixin for CTE
        self.where_clause = None
        self.order_by_clause = None
        self.join_clauses = []
        self.select_columns = [AllColumnsWildcard(self.backend().dialect)]
        self.limit_offset_clause = None
        self.group_by_having_clause = None
        self._adapt_params = True
        self._explain_enabled = False
        self._explain_options = {}

    def backend(self):
        """Get the backend for this query with context awareness.

        Returns the appropriate backend:
        1. Sync context backend if available
        2. Constructor-provided backend as fallback
        """
        from ..connection.pool import get_current_backend

        # Sync context takes priority
        context_backend = get_current_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to constructor-provided backend
        return self._backend

    # region CTE Methods
    def with_cte(
        self,
        name: str,
        query: Union[str, "bases.SQLQueryAndParams", "IQuery", "statements.QueryStatement"],
        columns: Optional[List[str]] = None,
        materialized: Optional[bool] = None,
    ):
        """Add a Common Table Expression (CTE) to this query.

        Args:
            name: Name of the CTE
            query: The query that defines the CTE. Best practice is to use IQuery instances
                   (such as ActiveQuery) or QueryStatement objects. Also supports raw SQL
                   string or SQLQueryAndParams (sql_string, params_tuple) for direct SQL input.
            columns: Optional list of column names for the CTE
            materialized: Whether the CTE should be materialized (for databases that support it)

        Returns:
            self for method chaining

        Example:
            # Recommended: Using ActiveQuery
            active_query = MyModel.query().select('col1', 'col2').where('col1 > ?', (10,))
            cte_query.with_cte('my_cte', active_query)

            # Recommended: Using QueryStatement
            query_expr = statements.QueryStatement(dialect, ...)
            cte_query.with_cte('my_cte', query_expr)

            # Supported but for demonstration: raw SQL with parameters
            cte_query.with_cte('my_cte', ("SELECT col1, col2 FROM table WHERE col1 > ?", (10,)))
        """
        # Get dialect from backend
        dialect = self.backend().dialect

        # CTEClause adds the surrounding parentheses itself, so a structured
        # query is passed as-is; wrapping it in Subquery would double them.
        if isinstance(query, str):
            query_expr = convert_qmark_placeholder(dialect, query)
        elif bases.QueryWithParams.holds(query):
            sql_string, params = query
            query_expr = (
                convert_qmark_placeholder(dialect, sql_string),
                tuple(params) if params is not None else (),
            )
        elif isinstance(query, IAsyncQuery):
            # Reject async queries to prevent sync/async mixing.
            # Although to_sql() is itself a sync/async-agnostic pure computation
            # (it only formats SQL and params, no I/O), a query object carries a
            # backend reference; embedding an async query into a sync CTEQuery
            # would produce a semantically inconsistent execution context.
            raise TypeError(
                f"CTEQuery (sync) cannot accept async query of type {type(query).__name__}. "
                "Use AsyncCTEQuery for async queries."
            )
        elif isinstance(query, IQuery):
            # ActiveQuery exposes a typed expression; fall back to (sql, params)
            # for IQuery implementations that do not.
            to_expr = getattr(query, "to_query_expression", None)
            query_expr = to_expr() if callable(to_expr) else tuple(query.to_sql())
        elif isinstance(query, statements.QueryStatement):
            query_expr = query
        else:
            # For other types, raise an error as they are not supported
            raise TypeError(
                f"Query type {type(query)} is not supported in CTE. "
                "Only str, SQLQueryAndParams, IQuery, and QueryStatement are supported."
            )

        # Create a CTEClause. The query-layer ``materialized`` tri-state is
        # translated to the expression layer's two parameters; the AR-layer
        # exposure of the split is decided later.
        cte_expr = CTEClause(
            dialect,
            name=name,
            query=query_expr,
            columns=columns,
            materialized=materialized is True,
            not_materialized=materialized is False,
        )

        # Add to the list of CTEs
        self._ctes.append(cte_expr)

        return self

    def from_cte(self, cte_name: str):
        """Specify which CTE to use as the source for the main query.

        Args:
            cte_name: Name of the CTE to use as the source for the main query

        Returns:
            self for method chaining
        """
        self._main_cte_name = cte_name
        return self

    def recursive(self, enabled: bool = True):
        """Set whether this CTE query should be recursive.

        Args:
            enabled: Whether to enable recursive mode

        Returns:
            self for method chaining
        """
        self._recursive = enabled
        return self

    def _build_with_statement(self) -> WithStatement:
        """Create the complete WITH statement, shared by to_sql() and explain()."""
        dialect = self.backend().dialect

        if self._main_cte_name:
            main_cte_name = self._main_cte_name
        else:
            if not self._ctes:
                raise ValueError("CTEQuery must have at least one CTE defined")
            main_cte_name = self._ctes[-1].name

        cte_names = [cte.name for cte in self._ctes]
        if main_cte_name not in cte_names:
            raise ValueError(f"CTE '{main_cte_name}' not found in defined CTEs: {cte_names}")

        main_query_expr = statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=NamedRelationRef(dialect, Table(dialect, main_cte_name)),
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=self.limit_offset_clause,
        )

        return WithStatement(
            dialect, ctes=self._ctes, query=main_query_expr, recursive=self._recursive
        )

    def to_query_expression(self) -> WithStatement:
        """Return the typed WITH statement, for use as a subquery operand."""
        return self._build_with_statement()

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Generate SQL for this CTE query using WithStatement.

        Note: Unlike BaseQueryMixin.to_sql(), this method constructs a complete WITH query
        using CTE expressions. The SQL generation follows the pattern:
        WITH [RECURSIVE] cte1 AS (query1), cte2 AS (query2), ...
        SELECT ... FROM ...

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        return self._build_with_statement().to_sql()

    def aggregate(self) -> List[Dict[str, Any]]:
        """
        Execute aggregate query for CTE and return results as a list of dictionaries.
        This overrides the `aggregate` method from `AggregateQueryMixin` to avoid
        dependencies on `model_class`.
        """
        if self._explain_enabled:
            dialect = self.backend().dialect
            query_expr = self._build_with_statement()

            explain_options = statements.ExplainOptions.resolve(dialect, **self._explain_options)
            explain_expr = statements.ExplainStatement(dialect, query_expr, explain_options)

            explain_sql, explain_params = explain_expr.to_sql()
            return self.backend().fetch_all(
                explain_sql,
                explain_params,
                log_context=self._build_log_context("cte", "cte_query"),
            )

        sql, params = self.to_sql()

        return self.backend().fetch_all(
            sql,
            params,
            log_context=self._build_log_context("cte", "cte_query"),
        )

    def union(self, other: "IQuery") -> "SetOperationQuery":
        """Perform a UNION operation with another query.

        Args:
            other: Another query object (IQuery)

        Returns:
            A new SetOperationQuery instance representing the UNION
        """
        from .set_operation import SetOperationQuery

        return SetOperationQuery(self, other, "UNION")

    def intersect(self, other: "IQuery") -> "SetOperationQuery":
        """Perform an INTERSECT operation with another query.

        Args:
            other: Another query object (IQuery)

        Returns:
            A new SetOperationQuery instance representing the INTERSECT
        """
        from .set_operation import SetOperationQuery

        return SetOperationQuery(self, other, "INTERSECT")

    def except_(self, other: "IQuery") -> "SetOperationQuery":
        """Perform an EXCEPT operation with another query.

        Args:
            other: Another query object (IQuery)

        Returns:
            A new SetOperationQuery instance representing the EXCEPT
        """
        from .set_operation import SetOperationQuery

        return SetOperationQuery(self, other, "EXCEPT")

    # endregion


class AsyncCTEQuery(
    AsyncAggregateQueryMixin,
    BaseQueryMixin,
    JoinQueryMixin,
    RangeQueryMixin,
    IAsyncCTEQuery,
    IAsyncSetOperationQuery,
):
    """AsyncCTEQuery implementation for Common Table Expression queries.

    AsyncCTEQuery results are always returned as dictionaries since CTEs are temporary result sets,
    not model instances. This makes it ideal for complex analytical queries and reporting.

    Important differences from AsyncActiveQuery:
    - Does not require a model_class parameter in __init__ as CTEs are temporary
      result sets, not tied to specific model schemas
    - to_sql() method has different implementation logic compared to BaseQueryMixin,
      specifically handling WITH clause construction
    - Results are always dictionaries, no model instantiation occurs

    When constructing queries that include wildcards (SELECT *), the system
    automatically uses AllColumnsWildcard instead of Parameter("*") to avoid
    treating the wildcard as a parameter value. This ensures correct SQL generation.
    """

    # region Instance Attributes
    _ctes: List[CTEClause]
    _main_cte_name: Optional[str]
    _recursive: bool
    # endregion

    def __init__(self, backend: AsyncStorageBackend):
        """Initialize AsyncCTE Query.

        Args:
            backend: The async storage backend to use for this query
        """
        # Check that the backend IS an async backend (async version should use async backend)
        if not isinstance(backend, AsyncStorageBackend):
            raise TypeError(
                f"AsyncCTEQuery requires an AsyncStorageBackend, got {type(backend).__name__}"
            )

        # Check that the backend's dialect supports CTEs
        dialect = backend.dialect
        if not dialect.supports_basic_cte():
            raise UnsupportedFeatureError(
                dialect.name,
                "CTE (Common Table Expressions)",
                "This backend does not support CTE queries. "
                "Check dialect.supports_basic_cte() before building a CTEQuery.",
            )

        super().__init__(backend)  # Initialize BaseQueryMixin with backend
        self._backend = backend
        self._ctes = []
        self._main_cte_name = None
        self._recursive = False

        # Initialize attributes from BaseQueryMixin for CTE
        self.where_clause = None
        self.order_by_clause = None
        self.join_clauses = []
        self.select_columns = [AllColumnsWildcard(self.backend().dialect)]
        self.limit_offset_clause = None
        self.group_by_having_clause = None
        self._adapt_params = True
        self._explain_enabled = False
        self._explain_options = {}

    def backend(self):
        """Get the backend for this query with context awareness.

        Returns the appropriate backend:
        1. Async context backend if available
        2. Constructor-provided backend as fallback
        """
        from ..connection.pool import get_current_async_backend

        # Async context takes priority
        context_backend = get_current_async_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to constructor-provided backend
        return self._backend

    # region CTE Methods
    def with_cte(
        self,
        name: str,
        query: Union[str, "bases.SQLQueryAndParams", "IQuery", "statements.QueryStatement"],
        columns: Optional[List[str]] = None,
        materialized: Optional[bool] = None,
    ):
        """Add a Common Table Expression (CTE) to this query.

        Args:
            name: Name of the CTE
            query: The query that defines the CTE. Best practice is to use IQuery instances
                   (such as ActiveQuery) or QueryStatement objects. Also supports raw SQL
                   string or SQLQueryAndParams (sql_string, params_tuple) for direct SQL input.
            columns: Optional list of column names for the CTE
            materialized: Whether the CTE should be materialized (for databases that support it)

        Returns:
            self for method chaining

        Example:
            # Recommended: Using ActiveQuery
            active_query = MyModel.query().select('col1', 'col2').where('col1 > ?', (10,))
            cte_query.with_cte('my_cte', active_query)

            # Recommended: Using QueryStatement
            query_expr = statements.QueryStatement(dialect, ...)
            cte_query.with_cte('my_cte', query_expr)

            # Supported but for demonstration: raw SQL with parameters
            cte_query.with_cte('my_cte', ("SELECT col1, col2 FROM table WHERE col1 > ?", (10,)))
        """
        # Get dialect from backend
        dialect = self.backend().dialect

        # CTEClause adds the surrounding parentheses itself, so a structured
        # query is passed as-is; wrapping it in Subquery would double them.
        if isinstance(query, str):
            query_expr = convert_qmark_placeholder(dialect, query)
        elif bases.QueryWithParams.holds(query):
            sql_string, params = query
            query_expr = (
                convert_qmark_placeholder(dialect, sql_string),
                tuple(params) if params is not None else (),
            )
        elif isinstance(query, IAsyncQuery):
            # Accept async IAsyncQuery (including AsyncActiveQuery and
            # AsyncSetOperationQuery). Prefer its typed expression when it has
            # one; otherwise the (sql, params) pair is a valid CTE body.
            to_expr = getattr(query, "to_query_expression", None)
            query_expr = to_expr() if callable(to_expr) else tuple(query.to_sql())
        elif isinstance(query, IQuery):
            # Reject sync queries to prevent sync/async mixing. The async query
            # types are dispatched above via IAsyncQuery; anything reaching here
            # as an IQuery (but not IAsyncQuery) is a sync query.
            raise TypeError(
                f"AsyncCTEQuery (async) cannot accept sync query of type {type(query).__name__}. "
                "Use CTEQuery for sync queries."
            )
        elif isinstance(query, statements.QueryStatement):
            query_expr = query
        else:
            # For other types, raise an error as they are not supported
            raise TypeError(
                f"Query type {type(query)} is not supported in CTE. "
                "Only str, SQLQueryAndParams, IQuery, and QueryStatement are supported."
            )

        # Create a CTEClause. The query-layer ``materialized`` tri-state is
        # translated to the expression layer's two parameters; the AR-layer
        # exposure of the split is decided later.
        cte_expr = CTEClause(
            dialect,
            name=name,
            query=query_expr,
            columns=columns,
            materialized=materialized is True,
            not_materialized=materialized is False,
        )

        # Add to the list of CTEs
        self._ctes.append(cte_expr)

        return self

    def from_cte(self, cte_name: str):
        """Specify which CTE to use as the source for the main query.

        Args:
            cte_name: Name of the CTE to use as the source for the main query

        Returns:
            self for method chaining
        """
        self._main_cte_name = cte_name
        return self

    def recursive(self, enabled: bool = True):
        """Set whether this CTE query should be recursive.

        Args:
            enabled: Whether to enable recursive mode

        Returns:
            self for method chaining
        """
        self._recursive = enabled
        return self

    def _build_with_statement(self) -> WithStatement:
        """Create the complete WITH statement, shared by to_sql() and explain()."""
        dialect = self.backend().dialect

        if self._main_cte_name:
            main_cte_name = self._main_cte_name
        else:
            if not self._ctes:
                raise ValueError("CTEQuery must have at least one CTE defined")
            main_cte_name = self._ctes[-1].name

        cte_names = [cte.name for cte in self._ctes]
        if main_cte_name not in cte_names:
            raise ValueError(f"CTE '{main_cte_name}' not found in defined CTEs: {cte_names}")

        main_query_expr = statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=NamedRelationRef(dialect, Table(dialect, main_cte_name)),
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=self.limit_offset_clause,
        )

        return WithStatement(
            dialect, ctes=self._ctes, query=main_query_expr, recursive=self._recursive
        )

    def to_query_expression(self) -> WithStatement:
        """Return the typed WITH statement, for use as a subquery operand."""
        return self._build_with_statement()

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Generate SQL for this CTE query using WithStatement.

        Note: Unlike BaseQueryMixin.to_sql(), this method constructs a complete WITH query
        using CTE expressions. The SQL generation follows the pattern:
        WITH [RECURSIVE] cte1 AS (query1), cte2 AS (query2), ...
        SELECT ... FROM ...

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        return self._build_with_statement().to_sql()

    async def aggregate(self) -> List[Dict[str, Any]]:
        """
        Execute aggregate query for async CTE and return results as a list of dictionaries.
        This overrides the `aggregate` method from `AsyncAggregateQueryMixin` to avoid
        dependencies on `model_class`.
        """
        if self._explain_enabled:
            dialect = self.backend().dialect
            query_expr = self._build_with_statement()

            explain_options = statements.ExplainOptions.resolve(dialect, **self._explain_options)
            explain_expr = statements.ExplainStatement(dialect, query_expr, explain_options)

            explain_sql, explain_params = explain_expr.to_sql()
            return await self.backend().fetch_all(
                explain_sql,
                explain_params,
                log_context=self._build_log_context("cte", "cte_query"),
            )

        sql, params = self.to_sql()

        return await self.backend().fetch_all(
            sql,
            params,
            log_context=self._build_log_context("cte", "cte_query"),
        )

    def union(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform a UNION operation with another query.

        Args:
            other: Another query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the UNION
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "UNION")

    def intersect(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform an INTERSECT operation with another query.

        Args:
            other: Another query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the INTERSECT
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "INTERSECT")

    def except_(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform an EXCEPT operation with another query.

        Args:
            other: Another query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the EXCEPT
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "EXCEPT")

    # endregion
