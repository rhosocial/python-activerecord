# src/rhosocial/activerecord/backend/base/operations.py
"""
Defines mixins for high-level SQL data operations (INSERT, UPDATE, DELETE, FETCH),
implementing an Options-based pattern for clean, extensible, and type-safe APIs.
These mixins are designed to be composed into StorageBackend classes.
"""

from typing import Dict, Tuple, Type
from typing import List, Optional

from ..dialect.base import SQLDialectBase
from ..expression import InsertStatement, UpdateStatement, DeleteStatement, Parameter, Column
from ..expression.objects import Table
from ..expression.bases.bases import ToSQLProtocol
from ..expression.statements import ReturningClause, ValuesSource
from ..expression.predicates.predicates import InPredicate, ComparisonPredicate
from ..expression.functions.advanced_functions import CaseExpression
from ..options import (
    ExecutionOptions,
    InsertOptions,
    UpdateOptions,
    DeleteOptions,
    BulkInsertOptions,
    BulkUpdateOptions,
    LogContext,
    derive_log_context,
)
from ..result import QueryResult
from ..schema import StatementType
from ..type_adapter import SQLTypeAdapter
from .partition_pruning import advise_from_options


def execution_log_context(
    options,
    operation: Optional[str] = None,
) -> LogContext:
    """Build the logging context for a high-level operation's options."""
    return derive_log_context(
        getattr(options, "log_context", None),
        operation=operation,
        object_name=getattr(options, "table", None),
        schema=getattr(options, "schema_name", None),
    )


def is_sql_expression(obj) -> bool:
    """Check if an object is a valid SQL expression.

    A valid SQL expression must implement ToSQLProtocol and have a dialect
    that is an instance of SQLDialectBase.

    Args:
        obj: The object to check

    Returns:
        bool: True if the object is a valid SQL expression, False otherwise
    """
    return isinstance(obj, ToSQLProtocol) and isinstance(obj.dialect, SQLDialectBase)


class SQLOperationsMixin:
    """Mixin for high-level synchronous SQL data operations (INSERT, UPDATE, DELETE, FETCH)."""

    def insert(self, options: InsertOptions) -> QueryResult:
        """
        Inserts a record into the database using encapsulated InsertOptions.

        This method generates an `InsertStatement` and executes it.
        It uses the Options pattern to keep the method signature clean and extensible.

        Args:
            options (InsertOptions): An object encapsulating all parameters for the insert operation.
        Returns:
            QueryResult: The result of the insert operation.
        """
        # Process values - they may be literals or expression objects
        processed_values = []
        for v in options.data.values():
            # Check if the value is a SQL expression that should be used directly in SQL
            if is_sql_expression(v):
                # This is an expression object like FunctionCall, BinaryExpression, etc.
                processed_values.append(v)
            else:
                # This is a regular value that should be wrapped in a Parameter
                processed_values.append(Parameter(self.dialect, v))

        # Create a ValuesSource to use as the data source for the InsertStatement
        values_source = ValuesSource(self.dialect, [processed_values])

        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        insert_expr = InsertStatement(
            dialect=self.dialect,
            into=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            source=values_source,
            columns=list(options.data.keys()),
            returning=returning_clause,
        )

        sql, params = insert_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "insert"),
        )

        result = self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            self._handle_auto_commit_if_needed()

        return result

    def update(self, options: UpdateOptions) -> QueryResult:
        """
        Updates records in the database using encapsulated UpdateOptions.

        This method generates an `UpdateStatement` and executes it.
        It expects a `SQLPredicate` for the `where` clause.

        Args:
            options (UpdateOptions): An object encapsulating all parameters for the update operation.
        Returns:
            QueryResult: The result of the update operation.
        """
        # The write path advises on the partition layout exactly like the read
        # path does: same request, same verdict, a warning where the answer is
        # not-used. The write itself is never refused and never rewritten.
        advise_from_options(self, options.log_context, options.where)
        # Handle assignments - options.data may contain both literal values and expression objects
        assignments = {}

        # Process each item in the data dictionary
        for k, v in options.data.items():
            # Check if the value is a SQL expression that should be used directly in SQL
            if is_sql_expression(v):
                # This is an expression object like FunctionCall, BinaryExpression, etc.
                assignments[k] = v
            else:
                # This is a regular value that should be wrapped in a Parameter
                assignments[k] = Parameter(self.dialect, v)

        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        update_expr = UpdateStatement(
            dialect=self.dialect,
            table=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            assignments=assignments,
            where=options.where,
            returning=returning_clause,
        )

        sql, params = update_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "update"),
        )

        result = self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            self._handle_auto_commit_if_needed()

        return result

    def delete(self, options: DeleteOptions) -> QueryResult:
        """
        Deletes records from the database using encapsulated DeleteOptions.

        This method generates a `DeleteStatement` and executes it.
        It expects a `SQLPredicate` for the `where` clause.

        Args:
            options (DeleteOptions): An object encapsulating all parameters for the delete operation.
        Returns:
            QueryResult: The result of the delete operation.
        """
        # The write path advises on the partition layout exactly like the read
        # path does; see update() for the full note.
        advise_from_options(self, options.log_context, options.where)
        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        delete_expr = DeleteStatement(
            dialect=self.dialect,
            tables=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            where=options.where,
            returning=returning_clause,
        )

        sql, params = delete_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "delete"),
        )

        result = self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            self._handle_auto_commit_if_needed()

        return result

    def fetch_one(
        self,
        sql: str,
        params: Optional[Tuple] = None,
        column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None,
        column_mapping: Optional[Dict[str, str]] = None,
        log_context: Optional[LogContext] = None,
    ) -> Optional[Dict]:
        """
        Fetches a single record from the database.

        Args:
            sql (str): The SQL query string.
            params (Optional[Tuple]): Parameters for the SQL query.
            column_adapters (Optional[Dict]): Type adapters for processing result columns.
            column_mapping (Optional[Dict]): Mapping for renaming result columns.

        Returns:
            Optional[Dict]: A dictionary representing the fetched record, or None if no record found.
        """
        exec_options = ExecutionOptions(
            stmt_type=StatementType.DQL,
            column_adapters=column_adapters,
            column_mapping=column_mapping,
            log_context=log_context,
        )
        result = self.execute(sql, params, options=exec_options)
        return result.data[0] if result and result.data else None

    def fetch_all(
        self,
        sql: str,
        params: Optional[Tuple] = None,
        column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None,
        column_mapping: Optional[Dict[str, str]] = None,
        log_context: Optional[LogContext] = None,
    ) -> List[Dict]:
        """
        Fetches all matching records from the database.

        Args:
            sql (str): The SQL query string.
            params (Optional[Tuple]): Parameters for the SQL query.
            column_adapters (Optional[Dict]): Type adapters for processing result columns.
            column_mapping (Optional[Dict]): Mapping for renaming result columns.

        Returns:
            List[Dict]: A list of dictionaries, each representing a fetched record.
        """
        exec_options = ExecutionOptions(
            stmt_type=StatementType.DQL,
            column_adapters=column_adapters,
            column_mapping=column_mapping,
            log_context=log_context,
        )
        result = self.execute(sql, params, options=exec_options)
        return result.data or []

    def bulk_insert(self, options: BulkInsertOptions) -> QueryResult:
        """
        Inserts multiple rows into the database in a single INSERT statement.

        Generates: INSERT INTO table (col1, col2, ...) VALUES (...), (...), ...

        Args:
            options (BulkInsertOptions): Encapsulates all parameters for the bulk insert.
        Returns:
            QueryResult: The result of the bulk insert operation.
        """
        processed_rows = []
        for row in options.rows:
            processed_values = []
            for v in row:
                if is_sql_expression(v):
                    processed_values.append(v)
                else:
                    processed_values.append(Parameter(self.dialect, v))
            processed_rows.append(processed_values)

        values_source = ValuesSource(self.dialect, processed_rows)

        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        insert_expr = InsertStatement(
            dialect=self.dialect,
            into=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            source=values_source,
            columns=options.columns,
            returning=returning_clause,
        )

        sql, params = insert_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),
            log_context=execution_log_context(options, "bulk_insert"),
        )

        result = self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            self._handle_auto_commit_if_needed()

        return result

    def bulk_update(self, options: BulkUpdateOptions) -> QueryResult:
        """
        Updates multiple rows using CASE WHEN pattern in a single UPDATE statement.

        Generates:
            UPDATE table SET
              col1 = CASE WHEN pk = ? THEN ? WHEN pk = ? THEN ? END,
              col2 = CASE WHEN pk = ? THEN ? WHEN pk = ? THEN ? END
            WHERE pk IN (?, ?, ...)

        Args:
            options (BulkUpdateOptions): Encapsulates all parameters for the bulk update.
        Returns:
            QueryResult: The result of the bulk update operation.
        """
        pk_col = Column(self.dialect, options.pk_column)

        assignments = {}
        for field_name, values in options.field_values.items():
            cases = []
            for pk_val, field_val in zip(options.pk_values, values):
                condition = ComparisonPredicate(self.dialect, "=", pk_col, Parameter(self.dialect, pk_val))
                result_expr = Parameter(self.dialect, field_val)
                cases.append((condition, result_expr))
            case_expr = CaseExpression(self.dialect, cases=cases)
            assignments[field_name] = case_expr

        pk_literals = Parameter(self.dialect, options.pk_values)
        where_predicate = InPredicate(self.dialect, pk_col, pk_literals)

        update_expr = UpdateStatement(
            dialect=self.dialect,
            table=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            assignments=assignments,
            where=where_predicate,
        )

        sql, params = update_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            log_context=execution_log_context(options, "bulk_update"),
        )

        result = self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            self._handle_auto_commit_if_needed()

        return result


class AsyncSQLOperationsMixin:
    """Mixin for high-level asynchronous SQL data operations (INSERT, UPDATE, DELETE, FETCH)."""

    async def insert(self, options: InsertOptions) -> QueryResult:
        """
        Inserts a record asynchronously into the database using encapsulated InsertOptions.

        Args:
            options (InsertOptions): An object encapsulating all parameters for the insert operation.
        Returns:
            QueryResult: The result of the insert operation.
        """
        # Process values - they may be literals or expression objects
        processed_values = []
        for v in options.data.values():
            # Check if the value is a SQL expression that should be used directly in SQL
            if is_sql_expression(v):
                # This is an expression object like FunctionCall, BinaryExpression, etc.
                processed_values.append(v)
            else:
                # This is a regular value that should be wrapped in a Parameter
                processed_values.append(Parameter(self.dialect, v))

        # Create a ValuesSource to use as the data source for the InsertStatement
        values_source = ValuesSource(self.dialect, [processed_values])

        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        insert_expr = InsertStatement(
            dialect=self.dialect,
            into=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            source=values_source,
            columns=list(options.data.keys()),
            returning=returning_clause,
        )

        sql, params = insert_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "insert"),
        )

        result = await self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            await self._handle_auto_commit_if_needed()

        return result

    async def update(self, options: UpdateOptions) -> QueryResult:
        """
        Updates records asynchronously in the database using encapsulated UpdateOptions.

        Args:
            options (UpdateOptions): An object encapsulating all parameters for the update operation.
        Returns:
            QueryResult: The result of the update operation.
        """
        # Same advisory as the sync twin: the answer does not depend on which
        # one asks.
        advise_from_options(self, options.log_context, options.where)
        # Handle assignments - options.data may contain both literal values and expression objects
        assignments = {}

        # Process each item in the data dictionary
        for k, v in options.data.items():
            # Check if the value is a SQL expression that should be used directly in SQL
            if is_sql_expression(v):
                # This is an expression object like FunctionCall, BinaryExpression, etc.
                assignments[k] = v
            else:
                # This is a regular value that should be wrapped in a Parameter
                assignments[k] = Parameter(self.dialect, v)

        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        update_expr = UpdateStatement(
            dialect=self.dialect,
            table=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            assignments=assignments,
            where=options.where,
            returning=returning_clause,
        )

        sql, params = update_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "update"),
        )

        result = await self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            await self._handle_auto_commit_if_needed()

        return result

    async def delete(self, options: DeleteOptions) -> QueryResult:
        """
        Deletes records asynchronously from the database using encapsulated DeleteOptions.

        Args:
            options (DeleteOptions): An object encapsulating all parameters for the delete operation.
        Returns:
            QueryResult: The result of the delete operation.
        """
        # Same advisory as the sync twin; see update() for the full note.
        advise_from_options(self, options.log_context, options.where)
        # Create ReturningClause if returning_columns is specified
        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        delete_expr = DeleteStatement(
            dialect=self.dialect,
            tables=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            where=options.where,
            returning=returning_clause,
        )

        sql, params = delete_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,  # Keep as DML since it's still a data manipulation operation
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),  # Process result set if returning columns specified
            log_context=execution_log_context(options, "delete"),
        )

        result = await self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            await self._handle_auto_commit_if_needed()

        return result

    async def fetch_one(
        self,
        sql: str,
        params: Optional[Tuple] = None,
        column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None,
        column_mapping: Optional[Dict[str, str]] = None,
        log_context: Optional[LogContext] = None,
    ) -> Optional[Dict]:
        """
        Fetches a single record from the database asynchronously.

        Args:
            sql (str): The SQL query string.
            params (Optional[Tuple]): Parameters for the SQL query.
            column_adapters (Optional[Dict]): Type adapters for processing result columns.
            column_mapping (Optional[Dict]): Mapping for renaming result columns.

        Returns:
            Optional[Dict]: A dictionary representing the fetched record, or None if no record found.
        """
        exec_options = ExecutionOptions(
            stmt_type=StatementType.DQL,
            column_adapters=column_adapters,
            column_mapping=column_mapping,
            log_context=log_context,
        )
        result = await self.execute(sql, params, options=exec_options)
        return result.data[0] if result and result.data else None

    async def fetch_all(
        self,
        sql: str,
        params: Optional[Tuple] = None,
        column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None,
        column_mapping: Optional[Dict[str, str]] = None,
        log_context: Optional[LogContext] = None,
    ) -> List[Dict]:
        """
        Fetches all matching records from the database asynchronously.

        Args:
            sql (str): The SQL query string.
            params (Optional[Tuple]): Parameters for the SQL query.
            column_adapters (Optional[Dict]): Type adapters for processing result columns.
            column_mapping (Optional[Dict]): Mapping for renaming result columns.

        Returns:
            List[Dict]: A list of dictionaries, each representing a fetched record.
        """
        exec_options = ExecutionOptions(
            stmt_type=StatementType.DQL,
            column_adapters=column_adapters,
            column_mapping=column_mapping,
            log_context=log_context,
        )
        result = await self.execute(sql, params, options=exec_options)
        return result.data or []

    async def bulk_insert(self, options: BulkInsertOptions) -> QueryResult:
        """
        Inserts multiple rows asynchronously in a single INSERT statement.

        Args:
            options (BulkInsertOptions): Encapsulates all parameters for the bulk insert.
        Returns:
            QueryResult: The result of the bulk insert operation.
        """
        processed_rows = []
        for row in options.rows:
            processed_values = []
            for v in row:
                if is_sql_expression(v):
                    processed_values.append(v)
                else:
                    processed_values.append(Parameter(self.dialect, v))
            processed_rows.append(processed_values)

        values_source = ValuesSource(self.dialect, processed_rows)

        returning_clause = None
        if options.returning_columns:
            from ..expression import Column as ExprColumn

            returning_expressions = [ExprColumn(self.dialect, col) for col in options.returning_columns]
            returning_clause = ReturningClause(self.dialect, returning_expressions)

        insert_expr = InsertStatement(
            dialect=self.dialect,
            into=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            source=values_source,
            columns=options.columns,
            returning=returning_clause,
        )

        sql, params = insert_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            process_result_set=bool(options.returning_columns),
            log_context=execution_log_context(options, "bulk_insert"),
        )

        result = await self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            await self._handle_auto_commit_if_needed()

        return result

    async def bulk_update(self, options: BulkUpdateOptions) -> QueryResult:
        """
        Updates multiple rows asynchronously using CASE WHEN pattern.

        Args:
            options (BulkUpdateOptions): Encapsulates all parameters for the bulk update.
        Returns:
            QueryResult: The result of the bulk update operation.
        """
        pk_col = Column(self.dialect, options.pk_column)

        assignments = {}
        for field_name, values in options.field_values.items():
            cases = []
            for pk_val, field_val in zip(options.pk_values, values):
                condition = ComparisonPredicate(self.dialect, "=", pk_col, Parameter(self.dialect, pk_val))
                result_expr = Parameter(self.dialect, field_val)
                cases.append((condition, result_expr))
            case_expr = CaseExpression(self.dialect, cases=cases)
            assignments[field_name] = case_expr

        pk_literals = Parameter(self.dialect, options.pk_values)
        where_predicate = InPredicate(self.dialect, pk_col, pk_literals)

        update_expr = UpdateStatement(
            dialect=self.dialect,
            table=Table(
                self.dialect,
                options.table,
                schema_name=options.schema_name,
            ),
            assignments=assignments,
            where=where_predicate,
        )

        sql, params = update_expr.to_sql()

        exec_options = ExecutionOptions(
            stmt_type=StatementType.DML,
            column_adapters=options.column_adapters,
            column_mapping=options.column_mapping,
            log_context=execution_log_context(options, "bulk_update"),
        )

        result = await self.execute(sql, params, options=exec_options)

        if options.auto_commit:
            await self._handle_auto_commit_if_needed()

        return result
