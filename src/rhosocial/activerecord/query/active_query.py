# src/rhosocial/activerecord/query/active_query.py
"""ActiveQuery implementation."""

import logging
from typing import Any, Dict, List, Optional, Type

from ..backend.base import AsyncStorageBackend, StorageBackend
from ..backend.expression import AllColumnsWildcard, LimitOffsetClause, bases, statements
from ..backend.expression.bases import referenced_columns
from ..backend.expression.objects import Table
from ..backend.expression.sources import NamedRelationRef
from ..interface.model import IActiveRecord, IAsyncActiveRecord
from ..interface.query import (
    IActiveQuery,
    IAsyncActiveQuery,
    IAsyncQuery,
    IAsyncSetOperationQuery,
    IQuery,
    ISetOperationQuery,
    ThreadSafeDict,
)
from ..partition_advisory import warn_if_not_used
from .aggregate import AggregateQueryMixin, AsyncAggregateQueryMixin
from .async_join import AsyncJoinQueryMixin
from .async_relational import AsyncRelationalQueryMixin
from .base import BaseQueryMixin, reject_explain_on_model_query
from .join import JoinQueryMixin
from .range import RangeQueryMixin
from .relational import RelationalQueryMixin
from .set_operation import SetOperationQuery


def _warn_partial_key_scope(query: "IQuery") -> None:
    """Log when a model query leaves part of its key unconstrained.

    One function for both the sync and the async query classes, because the
    answer does not depend on which one asks: the model names the key, the
    WHERE tree says what it constrains, and the two are compared. A second
    copy of that comparison is a second place for it to drift.

    The framework does not fill in what was left out: no engine can say from
    the data which value a missing key column should take, so the caller
    supplies it or goes without. What this can do is say the difference out
    loud -- a query that constrains only part of a key matches every value of
    the rest, and on a table partitioned by one of those columns that is
    every partition, which is a cost the reader rarely intends and never sees.

    A warning rather than a refusal because the query is not wrong. Reading
    every month of a partitioned log is a legitimate question, and so is a
    lookup through a key the caller knows is partial; only the reader who
    thinks they wrote a row address is mistaken, and they are the one who
    needs the message. So the message names the table, names the columns, and
    says what the query will match.

    Two independent checks share one tree walk. The primary-key check fires when
    a keyed model's conditions leave part of the key unconstrained. The
    partition check has two paths: a backend that implements the pruning
    protocol answers for its engine's rules (a not-used verdict warns as a
    filterable ``PartitionPruningWarning``, the other verdicts stay silent), and
    one that does not keeps the engine-neutral arithmetic below -- so a
    backend that never heard of the protocol behaves exactly as it did before.
    The partition check must not be gated on the primary-key answer, because a
    partition key the primary key does not contain (or a keyless partitioned
    log) is exactly the case where the early return would swallow the warning.
    """
    model = query.model_class
    referenced = None
    wanted = set(model.required_pk_columns())
    if wanted:
        # No key column is the caller's to give, so no query can address a
        # row more completely than this one already does. Checking that first
        # also keeps the tree walk off the path of the ordinary single-key
        # model, which is every query this service runs.
        referenced = referenced_columns(query.where_clause)
        uncovered = wanted - referenced
        if uncovered:
            query._log(
                logging.WARNING,
                "query on %s leaves key column(s) %s unconstrained: it matches "
                "every value those columns can hold, so it is not a row "
                "lookup -- and on a table partitioned by one of them it scans "
                "every partition. Add the column(s) to the query if that is "
                "not the intent." % (model.table_name(), ", ".join(uncovered)),
            )
    partitioned_by = set(model.partition_key_columns())
    if not partitioned_by:
        return
    if referenced is None:
        referenced = referenced_columns(query.where_clause)
    answered = warn_if_not_used(model, query.where_clause, _query_backend(query))
    if answered is not None:
        # The dialect answered for its engine's rules: a not-used verdict has
        # already warned (as a filterable PartitionPruningWarning), and the
        # other two verdicts are deliberately silent.
        return
    if partitioned_by & referenced:
        return
    query._log(
        logging.WARNING,
        "query on %s constrains none of its partition key column(s) %s: it "
        "reads every partition instead of the one(s) those columns select. "
        "Add the column(s) to the query if that is not the intent."
        % (model.table_name(), ", ".join(sorted(partitioned_by))),
    )


def _query_backend(query: "IQuery") -> Any:
    """The backend behind a query, or ``None`` when the query has none.

    Doubles in tests may carry no backend at all; the engine-neutral advisory
    stays the answer for them, exactly as before.
    """
    getter = getattr(query, "backend", None)
    if callable(getter):
        try:
            return getter()
        except Exception:  # pragma: no cover - a double without a backend
            return None
    return getter


class ActiveQuery(
    AggregateQueryMixin,
    BaseQueryMixin,
    JoinQueryMixin,
    RelationalQueryMixin,
    RangeQueryMixin,
    IActiveQuery,
    ISetOperationQuery,
):
    """ActiveQuery implementation for model-based queries.

    This class supports two types of aggregation:
    1. Simple aggregation: Functions like count/avg/min/max/sum that return scalar values when
       used at the end of a method chain
    2. Complex aggregation: Queries using .aggregate() method for more complex aggregations

    For selective column retrieval, it's generally recommended to retrieve all columns
    to maintain object consistency with the database state. Selective column retrieval
    may result in incomplete model instances.

    Important differences from CTEQuery:
    - Requires a model_class parameter in __init__ as ActiveQuery operates on specific model instances
    - Results are model instances by default
    - Supports relationship queries with model instantiation and association management

    When constructing queries that include wildcards (SELECT *), the system
    automatically uses AllColumnsWildcard instead of Parameter("*") to avoid
    treating the wildcard as a parameter value. This ensures correct SQL generation.
    """

    def __init__(self, model_class: Type[IActiveRecord]):
        """Initialize ActiveQuery with a model class.

        Args:
            model_class: The model class that this query targets
        """
        self.model_class = model_class
        super().__init__(self.model_class.backend())

        # Initialize attributes from BaseQueryMixin
        self.where_clause = None
        self.order_by_clause = None
        self.join_clauses = []
        self.select_columns = [AllColumnsWildcard(self.backend().dialect)]
        self.limit_offset_clause = None
        self.group_by_having_clause = None
        self._adapt_params = True
        self._explain_enabled = False
        self._explain_options = {}
        self._for_update_clause = None

        # Initialize attributes from JoinQueryMixin
        self.join_clause = None

        # Initialize attributes from RelationalQueryMixin
        self._eager_loads = ThreadSafeDict()

    def backend(self) -> StorageBackend:
        """Get storage backend instance with context awareness.

        Returns the appropriate backend:
        1. Sync context backend if available
        2. Model class backend as fallback
        """
        from ..connection.pool import get_current_backend

        # Sync context takes priority
        context_backend = get_current_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to model class backend
        return self.model_class.backend()

    def all(self) -> List[IActiveRecord]:
        """Execute query and return all matching records as model instances.

        This method executes the query and returns a list of model instances
        representing all matching records. The returned list will be empty if
        no records match the query conditions.

        Note: Calling .explain() before .all() has no effect. To get execution plans,
        use .explain() with .aggregate() instead: User.query().explain().aggregate()

        Returns:
            List[IActiveRecord]: List of model instances (empty if no matches)

        Examples:
            1. Using ActiveRecord field proxy (recommended)
            users = User.query().where(User.c.status == 'active').all()
            users = User.query().select(User.c.id, User.c.name).where(User.c.status == 'active').all()

            2. Using raw SQL string with parameters (use with caution)
            # Warning: When using raw SQL strings, you must ensure the query is safe from SQL injection
            users = User.query().where('status = ?', ('active',)).all()
            users = User.query().select('id', 'name').where('status = ?', ('active',)).all()
        """
        reject_explain_on_model_query(self, "all")
        # Get SQL and parameters
        sql, params = self.to_sql()

        # Fetch the raw rows: the backend returns column names and untouched
        # driver values. Column mapping and value conversion belong to the
        # model, which applies the same adapters used when writing.
        rows = self.backend().fetch_all(
            sql,
            params,
            log_context=self._build_log_context("select", "active_query"),
        )

        field_data_rows = [self.model_class._adapt_row_from_database(row) for row in rows]
        records = [
            self.model_class.create_from_database(field_data) for field_data in field_data_rows
        ]

        # Apply eager loading if configured via with_()
        self._apply_eager_loading(records)

        return records

    def one(self) -> Optional[IActiveRecord]:
        """Execute query and return the first matching record as a model instance.

        This method executes the query with a LIMIT 1 clause and returns either:
        - A single model instance if a matching record is found
        - None if no matching records exist

        Note: Calling .explain() before .one() has no effect. To get execution plans,
        use .limit(1).explain() with .aggregate() instead: User.query().limit(1).explain().aggregate()

        Returns:
            Optional[IActiveRecord]: Single model instance or None

        Examples:
            1. Using ActiveRecord field proxy (recommended)
            user = User.query().where(User.c.email == email).one()

            2. Handle potential None result
            if (user := User.query().where(User.c.email == email).one()):
                print(f"Found user: {user.name}")
            else:
                print("User not found")

            3. Using raw SQL string with parameters (use with caution)
            # Warning: When using raw SQL strings, you must ensure the query is safe from SQL injection
            user = User.query().where('email = ?', (email,)).one()
        """
        reject_explain_on_model_query(self, "one")
        # Get backend instance and dialect
        backend = self.backend()
        dialect = backend.dialect

        # Create a temporary QueryStatement with LIMIT 1
        from_clause = NamedRelationRef(
            dialect,
            Table(
                dialect,
                self.model_class.table_name(),
                schema_name=self.model_class.schema_name(),
            ),
        )

        # Create a temporary limit_offset_clause with LIMIT 1
        temp_limit_offset = LimitOffsetClause(dialect, limit=1)

        # Use the temporary limit_offset instead of the original one
        query_expr = statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=from_clause,
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=temp_limit_offset,  # Use temporary limit
            for_update=self._for_update_clause,  # Pass FOR UPDATE clause for row locking
        )

        # Generate SQL using the temporary QueryStatement
        sql, params = query_expr.to_sql()

        # Fetch a single raw row; the model maps columns and converts values.
        row = self.backend().fetch_one(
            sql,
            params,
            log_context=self._build_log_context("select", "active_query"),
        )

        if not row:
            return None

        field_data = self.model_class._adapt_row_from_database(row)
        record = self.model_class.create_from_database(field_data)

        # Apply eager loading if configured via with_()
        self._apply_eager_loading([record])

        return record

    def to_query_expression(self) -> "statements.QueryStatement":
        """Build the underlying QueryStatement for this query.

        Public so predicates (e.g. ``IN``) can embed this query as a
        subquery without reaching into private state.
        """
        # Get dialect from backend
        dialect = self.backend().dialect

        # Use the model's actual table name
        from_clause = NamedRelationRef(
            dialect,
            Table(
                dialect,
                self.model_class.table_name(),
                schema_name=self.model_class.schema_name(),
            ),
        )

        # Create QueryStatement with all components
        return statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=self.join_clause if self.join_clause else from_clause,
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=self.limit_offset_clause,
            for_update=self._for_update_clause,
        )

    def _warn_partial_key_scope(self) -> None:
        """Log when this query does not address rows by their whole key.

        The framework does not fill in what was left out: no engine can say
        from the data which value a missing key column should take, so the
        caller supplies it or goes without. What this can do is say the
        difference out loud -- a query that constrains only part of a key
        matches every value of the rest, and on a table partitioned by one of
        those columns that is every partition, which is a cost the reader
        rarely intends and never sees.

        A warning rather than a refusal because the query is not wrong. Reading
        every month of a partitioned log is a legitimate question, and so is a
        lookup through a key the caller knows is partial; only the reader who
        thinks they wrote a row address is mistaken, and they are the one who
        needs the message.
        """
        _warn_partial_key_scope(self)

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Generate the SQL query string and parameters for ActiveQuery.

        This method overrides the base implementation to use the model's table name
        instead of a placeholder.

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        self._warn_partial_key_scope()
        # Generate SQL using the QueryStatement
        return self.to_query_expression().to_sql()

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

    def update_all(self, values: Dict[str, object]) -> int:
        """
        Execute a bulk UPDATE on all records matching the current query conditions.

        This is a SQL-level operation that does NOT load model instances,
        trigger events, or execute validation.

        Args:
            values: Dictionary mapping field names (or Column proxies) to new values.

        Returns:
            Number of affected rows.

        Raises:
            ReadOnlyError: If the model is read-only.

        Example:
            User.query().where(User.c.status == 'inactive').update_all({User.c.status: 'archived'})
        """
        self.model_class.refuse_read_only("update_all")
        from ..backend.expression import ColumnBase
        from ..backend.options import UpdateOptions

        backend = self.backend()

        data = {}
        for key, value in values.items():
            if isinstance(key, ColumnBase):
                col_name = key.name
            elif isinstance(key, str):
                col_name = self.model_class.get_column_name(key)
            else:
                col_name = str(key)
            data[col_name] = value

        if not self.where_clause:
            raise ValueError(
                "update_all requires a WHERE clause. Use .where() to specify conditions."
            )

        update_opts = UpdateOptions(
            table=self.model_class.table_name(),
            schema_name=self.model_class.schema_name(),
            data=data,
            where=self.where_clause,
        )
        result = backend.update(update_opts)
        return result.affected_rows

    def delete_all(self) -> int:
        """
        Execute a bulk DELETE on all records matching the current query conditions.

        This is a SQL-level operation that does NOT load model instances,
        trigger events, or execute validation.

        Returns:
            Number of affected rows.

        Raises:
            ReadOnlyError: If the model is read-only.

        Example:
            User.query().where(User.c.last_login < cutoff_date).delete_all()
        """
        self.model_class.refuse_read_only("delete_all")
        from ..backend.options import DeleteOptions

        backend = self.backend()

        if not self.where_clause:
            raise ValueError(
                "delete_all requires a WHERE clause. Use .where() to specify conditions."
            )

        delete_opts = DeleteOptions(
            table=self.model_class.table_name(),
            schema_name=self.model_class.schema_name(),
            where=self.where_clause,
        )
        result = backend.delete(delete_opts)
        return result.affected_rows

    def _apply_eager_loading(self, records: List[IActiveRecord]) -> None:
        """Apply eager loading after fetching records (sync).

        Delegates to RelationalQueryMixin._execute_eager_loading_for with a
        sync loader closure that calls batch_load directly.
        """

        def _sync_loader(relation, recs, base_query):
            return relation.batch_load(recs, base_query)

        self._execute_eager_loading_for(records, _sync_loader)

    def _log(self, level: int, msg: str, *args, **kwargs) -> None:
        """Log query-related messages using model's logger."""
        if self.model_class:
            if "offset" not in kwargs:
                kwargs["offset"] = 1
            self.model_class.log(level, msg, *args, **kwargs)


class AsyncActiveQuery(
    AsyncAggregateQueryMixin,
    BaseQueryMixin,
    AsyncJoinQueryMixin,
    AsyncRelationalQueryMixin,  # async eager loading execution
    RangeQueryMixin,
    IAsyncActiveQuery,
    IAsyncSetOperationQuery,
):
    """AsyncActiveQuery implementation for model-based queries.

    This class supports two types of aggregation:
    1. Simple aggregation: Functions like count/avg/min/max/sum that return scalar values when
       used at the end of a method chain
    2. Complex aggregation: Queries using .aggregate() method for more complex aggregations

    For selective column retrieval, it's generally recommended to retrieve all columns
    to maintain object consistency with the database state. Selective column retrieval
    may result in incomplete model instances.

    Important differences from AsyncCTEQuery:
    - Requires a model_class parameter in __init__ as AsyncActiveQuery operates on specific model instances
    - Results are model instances by default
    - Supports relationship queries with model instantiation and association management

    When constructing queries that include wildcards (SELECT *), the system
    automatically uses AllColumnsWildcard instead of Parameter("*") to avoid
    treating the wildcard as a parameter value. This ensures correct SQL generation.
    """

    def __init__(self, model_class: Type[IAsyncActiveRecord]):
        """Initialize AsyncActiveQuery with a model class.

        Args:
            model_class: The model class that this query targets
        """
        self.model_class = model_class
        super().__init__(self.model_class.backend())

        # Initialize attributes from BaseQueryMixin
        self.where_clause = None
        self.order_by_clause = None
        self.join_clauses = []
        self.select_columns = [AllColumnsWildcard(self.backend().dialect)]
        self.limit_offset_clause = None
        self.group_by_having_clause = None
        self._adapt_params = True
        self._explain_enabled = False
        self._explain_options = {}
        self._for_update_clause = None

        # Initialize attributes from JoinQueryMixin
        self.join_clause = None

        # Initialize attributes from RelationalQueryMixin
        self._eager_loads = ThreadSafeDict()

    def backend(self) -> AsyncStorageBackend:
        """Get the backend for this query with context awareness.

        Returns the appropriate backend:
        1. Async context backend if available
        2. Model class backend as fallback
        """
        from ..connection.pool import get_current_async_backend

        # Async context takes priority
        context_backend = get_current_async_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to model class backend
        return self.model_class.backend()

    async def all(self) -> List[IActiveRecord]:
        """Execute query asynchronously and return all matching records as model instances.

        This method executes the query and returns a list of model instances
        representing all matching records. The returned list will be empty if
        no records match the query conditions.

        Note: Calling .explain() before .all() has no effect. To get execution plans,
        use .explain() with .aggregate() instead: User.query().explain().aggregate()

        Returns:
            List[IActiveRecord]: List of model instances (empty if no matches)

        Examples:
            1. Using ActiveRecord field proxy (recommended)
            users = await User.query().where(User.c.status == 'active').all()
            users = await User.query().select(User.c.id, User.c.name).where(User.c.status == 'active').all()

            2. Using raw SQL string with parameters (use with caution)
            # Warning: When using raw SQL strings, you must ensure the query is safe from SQL injection
            users = await User.query().where('status = ?', ('active',)).all()
            users = await User.query().select('id', 'name').where('status = ?', ('active',)).all()
        """
        reject_explain_on_model_query(self, "all")
        # Get SQL and parameters
        sql, params = self.to_sql()

        # Fetch raw rows; the model maps columns and converts values.
        rows = await self.backend().fetch_all(
            sql,
            params,
            log_context=self._build_log_context("select", "active_query"),
        )

        field_data_rows = [self.model_class._adapt_row_from_database(row) for row in rows]
        records = [
            self.model_class.create_from_database(field_data) for field_data in field_data_rows
        ]

        # Apply eager loading if configured via with_()
        await self._apply_eager_loading(records)

        return records

    async def one(self) -> Optional[IActiveRecord]:
        """Execute query asynchronously and return the first matching record as a model instance.

        This method executes the query with a LIMIT 1 clause and returns either:
        - A single model instance if a matching record is found
        - None if no matching records exist

        Note: Calling .explain() before .one() has no effect. To get execution plans,
        use .limit(1).explain() with .aggregate() instead: User.query().limit(1).explain().aggregate()

        Returns:
            Optional[IActiveRecord]: Single model instance or None

        Examples:
            1. Using ActiveRecord field proxy (recommended)
            user = await User.query().where(User.c.email == email).one()

            2. Handle potential None result
            if (user := await User.query().where(User.c.email == email).one()):
                print(f"Found user: {user.name}")
            else:
                print("User not found")

            3. Using raw SQL string with parameters (use with caution)
            # Warning: When using raw SQL strings, you must ensure the query is safe from SQL injection
            user = await User.query().where('email = ?', (email,)).one()
        """
        reject_explain_on_model_query(self, "one")
        # Get backend instance and dialect
        backend = self.backend()
        dialect = backend.dialect

        # Create a temporary QueryStatement with LIMIT 1
        from_clause = NamedRelationRef(
            dialect,
            Table(
                dialect,
                self.model_class.table_name(),
                schema_name=self.model_class.schema_name(),
            ),
        )

        # Create a temporary limit_offset_clause with LIMIT 1
        temp_limit_offset = LimitOffsetClause(dialect, limit=1)

        # Use the temporary limit_offset instead of the original one
        query_expr = statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=from_clause,
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=temp_limit_offset,  # Use temporary limit
            for_update=self._for_update_clause,  # Pass FOR UPDATE clause for row locking
        )

        # Generate SQL using the temporary QueryStatement
        sql, params = query_expr.to_sql()

        # Fetch a single raw row; the model maps columns and converts values.
        row = await self.backend().fetch_one(
            sql,
            params,
            log_context=self._build_log_context("select", "active_query"),
        )

        if not row:
            return None

        field_data = self.model_class._adapt_row_from_database(row)
        record = self.model_class.create_from_database(field_data)

        # Apply eager loading if configured via with_()
        await self._apply_eager_loading([record])

        return record

    def _warn_partial_key_scope(self) -> None:
        """Log when this query does not address rows by their whole key.

        The async twin's call into the shared check; documented on the
        sync side. Kept as a one-liner so the two cannot disagree about
        when a scope is warned about.
        """
        _warn_partial_key_scope(self)

    def to_query_expression(self) -> "statements.QueryStatement":
        """Build the underlying QueryStatement for this async query.

        Public so CTE and set-operation builders can embed the query as a typed
        expression without rendering it to SQL text first. Mirrors the sync
        :meth:`ActiveQuery.to_query_expression`.
        """
        dialect = self.backend().dialect

        from_clause = NamedRelationRef(
            dialect,
            Table(
                dialect,
                self.model_class.table_name(),
                schema_name=self.model_class.schema_name(),
            ),
        )

        return statements.QueryStatement(
            dialect,
            select=self.select_columns,
            from_=self.join_clause if self.join_clause else from_clause,
            where=self.where_clause,
            group_by_having=self.group_by_having_clause,
            order_by=self.order_by_clause,
            limit_offset=self.limit_offset_clause,
            for_update=self._for_update_clause,
        )

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Generate the SQL query string and parameters for AsyncActiveQuery.

        This method overrides the base implementation to use the model's table name
        instead of a placeholder.

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        self._warn_partial_key_scope()
        return self.to_query_expression().to_sql()

    def union(self, other: "IAsyncQuery") -> "IAsyncSetOperationQuery":
        """Perform a UNION operation with another query.

        Args:
            other: Another async query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the UNION
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "UNION")

    def intersect(self, other: "IAsyncQuery") -> "IAsyncSetOperationQuery":
        """Perform an INTERSECT operation with another query.

        Args:
            other: Another async query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the INTERSECT
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "INTERSECT")

    def except_(self, other: "IAsyncQuery") -> "IAsyncSetOperationQuery":
        """Perform an EXCEPT operation with another query.

        Args:
            other: Another async query object (IAsyncQuery)

        Returns:
            A new AsyncSetOperationQuery instance representing the EXCEPT
        """
        from .set_operation import AsyncSetOperationQuery

        return AsyncSetOperationQuery(self, other, "EXCEPT")

    async def update_all(self, values: Dict[str, object]) -> int:
        """
        Execute a bulk UPDATE asynchronously on all records matching the current query conditions.

        This is a SQL-level operation that does NOT load model instances,
        trigger events, or execute validation.

        Args:
            values: Dictionary mapping field names (or Column proxies) to new values.

        Returns:
            Number of affected rows.

        Raises:
            ReadOnlyError: If the model is read-only.
        """
        self.model_class.refuse_read_only("update_all")
        from ..backend.expression import ColumnBase
        from ..backend.options import UpdateOptions

        backend = self.backend()

        data = {}
        for key, value in values.items():
            if isinstance(key, ColumnBase):
                col_name = key.name
            elif isinstance(key, str):
                col_name = self.model_class.get_column_name(key)
            else:
                col_name = str(key)
            data[col_name] = value

        if not self.where_clause:
            raise ValueError(
                "update_all requires a WHERE clause. Use .where() to specify conditions."
            )

        update_opts = UpdateOptions(
            table=self.model_class.table_name(),
            schema_name=self.model_class.schema_name(),
            data=data,
            where=self.where_clause,
        )
        result = await backend.update(update_opts)
        return result.affected_rows

    async def delete_all(self) -> int:
        """
        Execute a bulk DELETE asynchronously on all records matching the current query conditions.

        This is a SQL-level operation that does NOT load model instances,
        trigger events, or execute validation.

        Returns:
            Number of affected rows.

        Raises:
            ReadOnlyError: If the model is read-only.
        """
        self.model_class.refuse_read_only("delete_all")
        from ..backend.options import DeleteOptions

        backend = self.backend()

        if not self.where_clause:
            raise ValueError(
                "delete_all requires a WHERE clause. Use .where() to specify conditions."
            )

        delete_opts = DeleteOptions(
            table=self.model_class.table_name(),
            schema_name=self.model_class.schema_name(),
            where=self.where_clause,
        )
        result = await backend.delete(delete_opts)
        return result.affected_rows

    async def _apply_eager_loading(self, records: List[IActiveRecord]) -> None:
        """Apply eager loading after fetching records (async).

        Delegates to AsyncRelationalQueryMixin._execute_eager_loading_for
        with an async loader closure that awaits batch_load.
        """

        async def _async_loader(relation, recs, base_query):
            return await relation.batch_load(recs, base_query)

        await self._execute_eager_loading_for(records, _async_loader)

    def _log(self, level: int, msg: str, *args, **kwargs) -> None:
        """Log query-related messages using model's logger."""
        if self.model_class:
            if "offset" not in kwargs:
                kwargs["offset"] = 1
            self.model_class.log(level, msg, *args, **kwargs)
