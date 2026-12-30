# src/rhosocial/activerecord/query/set_operation.py
"""SetOperationQuery implementation for constructing UNION, INTERSECT, and EXCEPT queries."""

from typing import Any, Dict, List, Optional, Union

from ..backend.base import AsyncStorageBackend, StorageBackend
from ..backend.expression import SetOperation, bases
from ..backend.options import LogContext
from ..interface import IAsyncQuery, IAsyncSetOperationQuery, IQuery, ISetOperationQuery
from ..logging.defaults import _LOGGER_QUERY
from ..logging.mixin import BackendLoggingMixin

# The set operation the expression node carries is a **word form**
# (``union`` / ``union_all`` / ``intersect`` / ``except``) — the wire enum.
# This query layer has always spoken SQL symbols at its public surface, so
# both spellings are accepted here and translated once, at the boundary.
_OPERATION_TO_OP = {
    "union": "union",
    "union_all": "union_all",
    "intersect": "intersect",
    "except": "except",
    "UNION": "union",
    "UNION ALL": "union_all",
    "INTERSECT": "intersect",
    "EXCEPT": "except",
}


def _to_op_word(operation: str) -> str:
    try:
        return _OPERATION_TO_OP[operation]
    except KeyError:
        raise ValueError(
            f"operation must be one of {sorted(set(_OPERATION_TO_OP.values()))} "
            f"(or its SQL symbol spelling), got {operation!r}"
        ) from None


def _set_operation_log_context(query) -> LogContext:
    """Describe a set operation for the backend execution logger."""
    model_class = getattr(query.left, "model_class", None)
    object_name = None
    schema = None
    if model_class is not None:
        table_name = getattr(model_class, "table_name", None)
        if callable(table_name):
            object_name = table_name()
        effective_schema = getattr(model_class, "effective_schema_name", None)
        if callable(effective_schema):
            schema = effective_schema()
    operation = _to_op_word(getattr(query, "operation", "union"))
    return LogContext(
        model=model_class,
        operation=operation,
        object_name=object_name,
        schema=schema,
        source="set_operation",
    )


class SetOperationQuery(ISetOperationQuery):
    """SetOperationQuery implementation for UNION, INTERSECT, and EXCEPT queries.

    This class allows combining results from multiple queries using set operations.
    It does not support query construction methods like WHERE, SELECT, etc.
    It only supports chaining other SetOperationQuery instances.

    This class can be instantiated directly for set operations, or created
    indirectly through union(), intersect(), except_() methods on ActiveQuery
    or CTEQuery instances.
    """

    # Instance-level custom logger name
    _logger_name: Optional[str] = None

    def _get_logger_name(self) -> str:
        """Determine the appropriate logger name for this query class.

        Naming rules:
        1. If _logger_name is set, use it directly
        2. For library query classes: Use 'rhosocial.activerecord.query.{ClassName}'
        3. For custom query classes: Use module namespace

        Returns:
            str: The logger name.
        """
        if self._logger_name:
            return self._logger_name

        # Library class: use semantic naming
        return f"{_LOGGER_QUERY}.{self.__class__.__name__}"

    def _log(self, level: int, msg: str, *args, **kwargs) -> None:
        """Log query-related messages using query's own logger."""
        logger_name = self._get_logger_name()
        backend = self.backend()
        config = getattr(backend, "_logging_config", None) or BackendLoggingMixin.__logging_config__
        logger = config.get_logger(logger_name)
        logger.log(level, msg, *args, **kwargs)

    def __init__(
        self,
        left: Union[ISetOperationQuery, IQuery],
        right: Union[ISetOperationQuery, IQuery],
        operation: str,
    ):
        self.left = left
        self.right = right
        self.operation = operation

        # Get backends first to check their types
        left_backend = left.backend()
        right_backend = right.backend()

        # Check that both operands use synchronous backends (not async backends)
        if isinstance(left_backend, AsyncStorageBackend):
            raise TypeError(
                f"SetOperationQuery does not support async backends. Left operand uses {type(left_backend).__name__}"
            )
        if isinstance(right_backend, AsyncStorageBackend):
            raise TypeError(
                f"SetOperationQuery does not support async backends. Right operand uses {type(right_backend).__name__}"
            )

        # Check backend consistency between left and right operands
        left_dialect = left_backend.dialect
        right_dialect = right_backend.dialect
        if type(left_dialect) is not type(right_dialect):
            raise ValueError(
                f"Different dialect types for left ({type(left_dialect)}) and right ({type(right_dialect)}) operands"
            )

        # Use SetOperation to represent the set operation
        self._set_op_expr = SetOperation(
            left_dialect,  # Use left's dialect as the main dialect
            op=_to_op_word(operation),
            left=self._convert_to_base_expression(left),
            right=self._convert_to_base_expression(right),
        )

        # Initialize explain-related attributes
        self._explain_enabled = False
        self._explain_options = {}

        # Call parent constructor with the left's backend since it's validated to be the same as right's
        super().__init__(left_backend)

    def _convert_to_base_expression(self, query: IQuery) -> bases.BaseExpression:
        """Convert a query object to a BaseExpression suitable for expression system.

        Since SetOperation belongs to the expression system, it should only accept
        BaseExpression objects, not high-level IQuery objects.
        """
        # If the query is a SetOperationQuery (which inherits from IQuery), get its underlying expression
        if isinstance(query, SetOperationQuery):
            return query._set_op_expr
        # Prefer the query's typed expression. SetOperation formats its operands
        # with to_sql(), so a bare (sql, params) pair cannot be used here.
        elif isinstance(query, IQuery):
            to_expr = getattr(query, "to_query_expression", None)
            if callable(to_expr):
                return to_expr()
            raise TypeError(
                f"Query type {type(query).__name__} has no typed expression and "
                "cannot be used as a set-operation operand."
            )
        else:
            # Fallback: This case might indicate a design issue or missing functionality
            # in how different query types are handled
            raise TypeError(f"Query type {type(query)} is not supported in set operations")

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Convert the set operation query to SQL and parameters."""
        # Use the SetOperation's to_sql method
        return self._set_op_expr.to_sql()

    def union(self, other: "IQuery") -> "SetOperationQuery":
        """Perform a UNION operation with another query."""
        return SetOperationQuery(self, other, "UNION")

    def intersect(self, other: "IQuery") -> "SetOperationQuery":
        """Perform an INTERSECT operation with another query."""
        return SetOperationQuery(self, other, "INTERSECT")

    def except_(self, other: "IQuery") -> "SetOperationQuery":
        """Perform an EXCEPT operation with another query."""
        return SetOperationQuery(self, other, "EXCEPT")

    def explain(self, **kwargs) -> "SetOperationQuery":
        """Enable EXPLAIN for the set operation query.

        This method enables the EXPLAIN functionality for the query, which provides information
        about how the database will execute the set operation query.

        Args:
            **kwargs: Backend-specific EXPLAIN options (e.g., format='TEXT', analyze=True)

        Returns:
            SetOperationQuery: Returns self for method chaining

        Example:
            plan = query1.union(query2).explain().aggregate()
        """
        self._explain_enabled = True
        self._explain_options = kwargs
        return self

    def aggregate(self) -> List[Dict[str, Any]]:
        """Execute the set operation query and return results as a list of dictionaries.

        This method executes the set operation (UNION, INTERSECT, EXCEPT) and returns
        the results as a list of dictionaries, where each dictionary represents a row
        with column names as keys. This is particularly useful for set operations
        or when you need raw data instead of model instances.

        If explain() has been called on the query, this method will return
        the execution plan instead of the actual results.

        Note: For queries that could normally return ActiveRecord instances (like with .one() or .all()),
        you can use .aggregate() to get raw dictionary results instead of model instances.
        This is useful when you want to avoid model instantiation overhead or when dealing
        with custom SELECT expressions that don't map directly to model fields.

        Examples:
            1. With set operations (returns multiple rows)
            result = query1.union(query2).aggregate()
            # Returns [{'id': 1, 'name': 'Alice'}, {'id': 2, 'name': 'Bob'}]

            2. With complex set operations
            result = query1.intersect(query2).aggregate()
            # Returns [{'id': 1, 'name': 'Alice'}]

            3. With explain enabled
            plan = query1.union(query2).explain().aggregate()
        """

        # Handle explain if enabled
        if self._explain_enabled:
            # Get backend instance and dialect
            backend = self.backend()
            dialect = backend.dialect

            # Create the underlying set operation expression
            from ..backend.expression.statements import ExplainOptions, ExplainStatement

            # Create ExplainStatement with the set operation expression and options
            explain_options = ExplainOptions.resolve(dialect, **self._explain_options)
            explain_expr = ExplainStatement(dialect, self._set_op_expr, explain_options)

            # Generate SQL for the EXPLAIN statement
            explain_sql, explain_params = explain_expr.to_sql()

            # Execute the EXPLAIN query using the backend
            result = backend.fetch_all(
                explain_sql,
                explain_params,
                log_context=_set_operation_log_context(self),
            )

            return result

        # Get SQL and parameters using the existing to_sql method
        sql, params = self.to_sql()

        # Execute the aggregate query
        backend = self.backend()
        result = backend.fetch_all(
            sql,
            params,
            log_context=_set_operation_log_context(self),
        )

        # Always return a list, even if empty
        return result

    def backend(self) -> "StorageBackend":
        """Get the backend for this query with context awareness.

        Returns the appropriate backend:
        1. Sync context backend if available
        2. Left operand's backend as fallback
        """
        from ..connection.pool import get_current_backend

        # Sync context takes priority
        context_backend = get_current_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to left operand's backend
        return self.left.backend()


class AsyncSetOperationQuery(IAsyncSetOperationQuery):
    """AsyncSetOperationQuery implementation for asynchronous UNION, INTERSECT, and EXCEPT queries.

    This class allows combining results from multiple async queries using set operations.
    It does not support query construction methods like WHERE, SELECT, etc.
    It only supports chaining other AsyncSetOperationQuery instances.

    This class can be instantiated directly for async set operations, or created
    indirectly through union(), intersect(), except_() methods on AsyncActiveQuery
    or AsyncCTEQuery instances.
    """

    # Instance-level custom logger name
    _logger_name: Optional[str] = None

    def _get_logger_name(self) -> str:
        """Determine the appropriate logger name for this query class.

        Naming rules:
        1. If _logger_name is set, use it directly
        2. For library query classes: Use 'rhosocial.activerecord.query.{ClassName}'
        3. For custom query classes: Use module namespace

        Returns:
            str: The logger name.
        """
        if self._logger_name:
            return self._logger_name

        # Library class: use semantic naming
        return f"{_LOGGER_QUERY}.{self.__class__.__name__}"

    def _log(self, level: int, msg: str, *args, **kwargs) -> None:
        """Log query-related messages using query's own logger."""
        logger_name = self._get_logger_name()
        backend = self.backend()
        config = getattr(backend, "_logging_config", None) or BackendLoggingMixin.__logging_config__
        logger = config.get_logger(logger_name)
        logger.log(level, msg, *args, **kwargs)

    def __init__(
        self,
        left: Union["IAsyncSetOperationQuery", "IAsyncQuery"],
        right: Union["IAsyncSetOperationQuery", "IAsyncQuery"],
        operation: str,
    ):
        self.left = left
        self.right = right
        self.operation = operation

        # Get backends first to check their types
        left_backend = left.backend()
        right_backend = right.backend()

        # Check that both operands use async backends (not sync backends)
        from ..backend.base import AsyncStorageBackend

        if not isinstance(left_backend, AsyncStorageBackend):
            raise TypeError(
                f"AsyncSetOperationQuery requires async backends. Left operand uses {type(left_backend).__name__}"
            )
        if not isinstance(right_backend, AsyncStorageBackend):
            raise TypeError(
                f"AsyncSetOperationQuery requires async backends. Right operand uses {type(right_backend).__name__}"
            )

        # Check backend consistency between left and right operands
        left_dialect = left_backend.dialect
        right_dialect = right_backend.dialect
        if type(left_dialect) is not type(right_dialect):
            raise ValueError(
                f"Different dialect types for left ({type(left_dialect)}) and right ({type(right_dialect)}) operands"
            )

        # Use SetOperation to represent the set operation
        self._set_op_expr = SetOperation(
            left_dialect,  # Use left's dialect as the main dialect
            op=_to_op_word(operation),
            left=self._convert_to_base_expression(left),
            right=self._convert_to_base_expression(right),
        )

        # Initialize explain-related attributes
        self._explain_enabled = False
        self._explain_options = {}

        # Call parent constructor with the left's backend since it's validated to be the same as right's
        super().__init__(left_backend)

    def _convert_to_base_expression(self, query: IAsyncQuery) -> bases.BaseExpression:
        """Convert an async query object to a BaseExpression suitable for expression system.

        Since SetOperation belongs to the expression system, it should only accept
        BaseExpression objects, not high-level IAsyncQuery objects.
        """
        # If the query is an AsyncSetOperationQuery (which inherits from IAsyncQuery), get its underlying expression
        if isinstance(query, AsyncSetOperationQuery):
            return query._set_op_expr
        # Prefer the query's typed expression. SetOperation formats its operands
        # with to_sql(), so a bare (sql, params) pair cannot be used here.
        elif isinstance(query, IAsyncQuery):
            to_expr = getattr(query, "to_query_expression", None)
            if callable(to_expr):
                return to_expr()
            raise TypeError(
                f"Async query type {type(query).__name__} has no typed expression "
                "and cannot be used as a set-operation operand."
            )
        else:
            # Fallback: This case might indicate a design issue or missing functionality
            # in how different query types are handled
            raise TypeError(f"Query type {type(query)} is not supported in async set operations")

    def to_sql(self) -> "bases.SQLQueryAndParams":
        """Convert the async set operation query to SQL and parameters."""
        # Use the SetOperation's to_sql method
        return self._set_op_expr.to_sql()

    def union(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform a UNION operation with another async query."""
        return AsyncSetOperationQuery(self, other, "UNION")

    def intersect(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform an INTERSECT operation with another async query."""
        return AsyncSetOperationQuery(self, other, "INTERSECT")

    def except_(self, other: "IAsyncQuery") -> "AsyncSetOperationQuery":
        """Perform an EXCEPT operation with another async query."""
        return AsyncSetOperationQuery(self, other, "EXCEPT")

    def explain(self, **kwargs) -> "AsyncSetOperationQuery":
        """Enable EXPLAIN for the async set operation query.

        This method enables the EXPLAIN functionality for the async query, which provides information
        about how the database will execute the set operation query.

        Args:
            **kwargs: Backend-specific EXPLAIN options (e.g., format='TEXT', analyze=True)

        Returns:
            AsyncSetOperationQuery: Returns self for method chaining

        Example:
            plan = await query1.union(query2).explain().aggregate()
        """
        self._explain_enabled = True
        self._explain_options = kwargs
        return self

    async def aggregate(self) -> List[Dict[str, Any]]:
        """Execute the async set operation query and return results as a list of dictionaries.

        This method executes the async set operation (UNION, INTERSECT, EXCEPT) and returns
        the results as a list of dictionaries, where each dictionary represents a row
        with column names as keys. This is particularly useful for set operations
        or when you need raw data instead of model instances.

        If explain() has been called on the query, this method will return
        the execution plan instead of the actual results.

        Note: For queries that could normally return ActiveRecord instances (like with .one() or .all()),
        you can use .aggregate() to get raw dictionary results instead of model instances.
        This is useful when you want to avoid model instantiation overhead or when dealing
        with custom SELECT expressions that don't map directly to model fields.

        Examples:
            1. With set operations (returns multiple rows)
            result = await query1.union(query2).aggregate()
            # Returns [{'id': 1, 'name': 'Alice'}, {'id': 2, 'name': 'Bob'}]

            2. With complex set operations
            result = await query1.intersect(query2).aggregate()
            # Returns [{'id': 1, 'name': 'Alice'}]

            3. With explain enabled
            plan = await query1.union(query2).explain().aggregate()
        """

        # Handle explain if enabled
        if self._explain_enabled:
            # Get backend instance and dialect
            backend = self.backend()
            dialect = backend.dialect

            # Create the underlying set operation expression
            from ..backend.expression.statements import ExplainOptions, ExplainStatement

            # Create ExplainStatement with the set operation expression and options
            explain_options = ExplainOptions.resolve(dialect, **self._explain_options)
            explain_expr = ExplainStatement(dialect, self._set_op_expr, explain_options)

            # Generate SQL for the EXPLAIN statement
            explain_sql, explain_params = explain_expr.to_sql()

            # Execute the EXPLAIN query using the async backend
            result = await backend.fetch_all(
                explain_sql,
                explain_params,
                log_context=_set_operation_log_context(self),
            )

            return result

        # Get SQL and parameters using the existing to_sql method
        sql, params = self.to_sql()

        # Execute the aggregate query
        backend = self.backend()
        result = await backend.fetch_all(
            sql,
            params,
            log_context=_set_operation_log_context(self),
        )

        # Always return a list, even if empty
        return result

    def backend(self) -> "AsyncStorageBackend":
        """Get the backend for this query with context awareness.

        Returns the appropriate backend:
        1. Async context backend if available
        2. Left operand's backend as fallback
        """
        from ..connection.pool import get_current_async_backend

        # Async context takes priority
        context_backend = get_current_async_backend()
        if context_backend is not None:
            return context_backend

        # Fallback to left operand's backend
        return self.left.backend()
