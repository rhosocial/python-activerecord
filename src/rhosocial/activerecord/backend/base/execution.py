# src/rhosocial/activerecord/backend/base/execution.py
"""
Execution operations mixin for backend implementations.

This mixin provides the core execute methods for both synchronous and asynchronous
database operations. It handles the complete execution pipeline including parameter
preparation, SQL preparation, query execution, and result processing.
"""

import time
from typing import Optional, Tuple, List, Union, Dict

from ...logging.redaction import unwrap_sensitive
from ..errors import DatabaseError
from ..options import ExecutionOptions
from ..result import QueryResult
from ..schema import StatementType
from .execution_logging import (
    log_batch_start,
    log_batch_summary,
    log_execution_error,
    log_execution_start,
    log_execution_summary,
)
from .statement_scale import warn_statement_scale


class ExecutionMixin:
    """
    Mixin for the core synchronous execute method.

    This mixin provides the primary execution method for synchronous database operations.
    It implements the complete execution pipeline including:
    1. Connection management
    2. Parameter type adaptation
    3. SQL and parameter preparation
    4. Query execution
    5. Result set processing
    6. Transaction management
    7. Error handling

    The execute method follows the principle of centralized parameter type conversion,
    where all parameter adaptation happens in this single location to ensure consistent
    behavior across all database operations.
    """

    def execute(
        self, sql: str, params: Optional[Tuple] = None, *, options: Optional[ExecutionOptions] = None
    ) -> QueryResult:
        """
        Execute a SQL statement synchronously with comprehensive parameter and result processing.

        This method implements the complete execution pipeline for synchronous database
        operations. It handles connection management, parameter type adaptation, SQL
        preparation, query execution, and result processing in a single cohesive flow.

        The method follows the principle of centralized parameter type conversion,
        performing all parameter adaptations in this single location to ensure consistent
        behavior across all database operations. This avoids scattered type conversion
        logic that could lead to inconsistent behavior.

        Args:
            sql: The SQL statement to execute
            params: Optional tuple of parameter values to bind to the SQL statement
            options: ExecutionOptions object containing all execution parameters including:
                    - stmt_type: Type of SQL statement (DQL, DML, DDL, etc.)
                    - process_result_set: Whether to process result sets. When
                      None (the default) it is auto-detected: DQL, or any
                      statement that produced a result set (e.g. DML RETURNING).
                    - column_adapters: Type adapters for processing result columns
                    - column_mapping: Column name to field name mapping for results

        Returns:
            QueryResult object containing execution results including affected rows,
            duration, and optionally result data if process_result_set is True

        Raises:
            TypeConversionError: A parameter adapter or result adapter failed.
            ConnectionError: Connecting (explicitly or automatically) failed.
            IntegrityError: A constraint was violated.
            ConcurrencyError: A deadlock, lock wait, or serialization conflict won.
            QueryError: The statement or its bindings are invalid.
            TransactionError: The automatic commit failed after execution.
            DatabaseError: A backend-specific failure without a narrower category.
        """
        start_time = time.perf_counter()
        if options is None:
            options = ExecutionOptions(stmt_type=StatementType.DDL)

        params = unwrap_sensitive(params)
        log_execution_start(self, sql, params, options)
        try:
            if not self._connection:
                self.connect()

            stmt_type = options.stmt_type
            cursor = self._get_cursor()

            # Prepare parameters for database compatibility
            # This is the centralized location for parameter type conversion following the design principle
            prepared_params = params
            if params:
                # Get default adapter suggestions from backend
                all_suggestions = self.suggest_data_adapters().table

                # Create param_adapters for prepare_parameters for sequence parameters
                param_adapters = []
                for param_value in params:
                    py_type = type(param_value)
                    entry = all_suggestions.get(py_type)

                    if entry is not None and entry.value is not None:
                        param_adapters.append(entry.value)
                    else:
                        # If no specific adapter is found, append None (no conversion)
                        param_adapters.append(None)

                # Prepare the parameters using the backend's prepare_parameters method
                # This performs the actual type conversion from Python types to database-compatible types
                prepared_params = self.prepare_parameters(params, param_adapters)

            final_sql, final_params = self._prepare_sql_and_params(sql, prepared_params)
            warn_statement_scale(self, final_sql, len(final_params or ()))
            cursor = self._execute_query(cursor, final_sql, final_params)
            # An explicit request wins. Otherwise process a result set when the
            # statement either declared itself DQL or actually produced a result
            # set: DML with RETURNING has a cursor.description even though its
            # statement type is not DQL, and those rows belong in the result.
            if options.process_result_set is not None:
                is_select = options.process_result_set
            else:
                is_select = (
                    options.stmt_type == StatementType.DQL
                    or getattr(cursor, "description", None) is not None
                )
            data = self._process_result_set(cursor, is_select, options.column_adapters, options.column_mapping)
            duration = time.perf_counter() - start_time
            log_execution_summary(self, stmt_type, sql, cursor, data, duration, options)
            result = self._build_query_result(cursor, data, duration)
            self._handle_auto_commit_if_needed()
            return result
        except Exception as e:
            log_execution_error(self, e, options)
            if isinstance(e, DatabaseError):
                raise
            self._handle_execution_error(e)
            # _handle_error() is required to raise. Keep a defensive fallback so
            # a backend that forgets cannot turn a failure into a None result.
            raise DatabaseError(str(e)) from e

    def execute_many(
        self,
        sql: str,
        params_list: List[Tuple],
        *,
        options: Optional[ExecutionOptions] = None,
    ) -> Optional[QueryResult]:
        """
        Execute a SQL statement multiple times with different parameter sets (batch operation).

        This method performs a batch execution of the same SQL statement with multiple
        parameter sets. It's optimized for bulk operations like inserting multiple records
        or updating multiple rows with different values. Unlike the single execute method,
        this method does not perform individual parameter type conversion since it assumes
        the parameters are already in database-compatible format.

        Args:
            sql: The SQL statement to execute multiple times
            params_list: List of parameter tuples, each containing values for one execution
            options: Optional ExecutionOptions carrying the logging context

        Returns:
            QueryResult object containing total affected rows and execution duration.

        Raises:
            TypeConversionError: A parameter adapter or result adapter failed.
            ConnectionError: Connecting (explicitly or automatically) failed.
            IntegrityError: A constraint was violated.
            ConcurrencyError: A deadlock, lock wait, or serialization conflict won.
            QueryError: The statement or its bindings are invalid.
            TransactionError: The automatic commit failed after execution.
            DatabaseError: A backend-specific failure without a narrower category.

        Note:
            This method expects all parameters in params_list to be already database-compatible.
            It does not perform individual type conversion for each parameter set.
            The caller is responsible for ensuring parameters are properly formatted.
        """
        if options is None:
            options = ExecutionOptions(stmt_type=StatementType.DML)
        params_list = [unwrap_sensitive(params) for params in params_list]
        log_batch_start(self, sql, params_list, options)
        start_time = time.perf_counter()
        try:
            if not self._connection:
                self.connect()
            cursor = self._get_cursor()
            final_sql, _ = self._prepare_sql_and_params(sql, None)
            # One execution's scale is the statement plus one parameter set;
            # the repetition count is the batch layer's concern, not this one's.
            warn_statement_scale(
                self, final_sql, len(params_list[0]) if params_list else 0
            )
            cursor.executemany(final_sql, params_list)
            duration = time.perf_counter() - start_time
            log_batch_summary(self, sql, params_list, cursor.rowcount, duration, options)
            self._handle_auto_commit_if_needed()
            return QueryResult(affected_rows=cursor.rowcount, duration=duration)
        except Exception as e:
            log_execution_error(self, e, options)
            if isinstance(e, DatabaseError):
                raise
            self._handle_execution_error(e)
            raise DatabaseError(str(e)) from e


class AsyncExecutionMixin:
    """
    Mixin for the core asynchronous execute method.

    This mixin provides the primary execution method for asynchronous database operations.
    It implements the same complete execution pipeline as the synchronous version but
    using async/await syntax for non-blocking database operations. The pipeline includes:
    1. Async connection management
    2. Parameter type adaptation
    3. SQL and parameter preparation
    4. Async query execution
    5. Async result set processing
    6. Async transaction management
    7. Async error handling

    Like its synchronous counterpart, this method centralizes parameter type conversion
    in a single location to ensure consistent behavior across all async database operations.
    """

    async def execute(
        self, sql: str, params: Optional[Tuple] = None, *, options: Optional[ExecutionOptions] = None
    ) -> QueryResult:
        """
        Execute a SQL statement asynchronously with comprehensive parameter and result processing.

        This method implements the complete execution pipeline for asynchronous database
        operations. It handles async connection management, parameter type adaptation,
        SQL preparation, async query execution, and async result processing in a single
        cohesive flow.

        The method follows the principle of centralized parameter type conversion,
        performing all parameter adaptations in this single location to ensure consistent
        behavior across all database operations, whether synchronous or asynchronous.

        Args:
            sql: The SQL statement to execute
            params: Optional tuple of parameter values to bind to the SQL statement
            options: ExecutionOptions object containing all execution parameters including:
                    - stmt_type: Type of SQL statement (DQL, DML, DDL, etc.)
                    - process_result_set: Whether to process result sets. When
                      None (the default) it is auto-detected: DQL, or any
                      statement that produced a result set (e.g. DML RETURNING).
                    - column_adapters: Type adapters for processing result columns
                    - column_mapping: Column name to field name mapping for results

        Returns:
            QueryResult object containing execution results including affected rows,
            duration, and optionally result data if process_result_set is True

        Raises:
            TypeConversionError: A parameter adapter or result adapter failed.
            ConnectionError: Connecting (explicitly or automatically) failed.
            IntegrityError: A constraint was violated.
            ConcurrencyError: A deadlock, lock wait, or serialization conflict won.
            QueryError: The statement or its bindings are invalid.
            TransactionError: The automatic commit failed after execution.
            DatabaseError: A backend-specific failure without a narrower category.
        """
        start_time = time.perf_counter()
        if options is None:
            options = ExecutionOptions(stmt_type=StatementType.DDL)

        params = unwrap_sensitive(params)
        log_execution_start(self, sql, params, options)
        try:
            if not self._connection:
                await self.connect()

            stmt_type = options.stmt_type
            cursor = await self._get_cursor()

            # Prepare parameters for database compatibility
            # This is the centralized location for parameter type conversion following the design principle
            prepared_params = params
            if params:
                # Get default adapter suggestions from backend
                all_suggestions = self.suggest_data_adapters().table

                # Create param_adapters for prepare_parameters for sequence parameters
                param_adapters = []
                for param_value in params:
                    py_type = type(param_value)
                    entry = all_suggestions.get(py_type)

                    if entry is not None and entry.value is not None:
                        param_adapters.append(entry.value)
                    else:
                        # If no specific adapter is found, append None (no conversion)
                        param_adapters.append(None)

                # Prepare the parameters using the backend's prepare_parameters method
                # This performs the actual type conversion from Python types to database-compatible types
                prepared_params = self.prepare_parameters(params, param_adapters)

            final_sql, final_params = self._prepare_sql_and_params(sql, prepared_params)
            warn_statement_scale(self, final_sql, len(final_params or ()))
            cursor = await self._execute_query(cursor, final_sql, final_params)
            # Same rule as the synchronous path: an explicit request wins;
            # otherwise a produced result set is processed even for DML.
            if options.process_result_set is not None:
                is_select = options.process_result_set
            else:
                is_select = (
                    options.stmt_type == StatementType.DQL
                    or getattr(cursor, "description", None) is not None
                )
            data = await self._process_result_set(cursor, is_select, options.column_adapters, options.column_mapping)
            duration = time.perf_counter() - start_time
            log_execution_summary(self, stmt_type, sql, cursor, data, duration, options)
            result = self._build_query_result(cursor, data, duration)
            await self._handle_auto_commit_if_needed()
            return result
        except Exception as e:
            log_execution_error(self, e, options)
            if isinstance(e, DatabaseError):
                raise
            await self._handle_execution_error(e)
            # Same defensive contract as the synchronous execute.
            raise DatabaseError(str(e)) from e

    async def execute_many(
        self,
        sql: str,
        params_list: List[Union[Tuple, Dict]],
        *,
        options: Optional[ExecutionOptions] = None,
    ) -> Optional[QueryResult]:
        """
        Execute a SQL statement multiple times with different parameter sets asynchronously (batch operation).

        This method performs an asynchronous batch execution of the same SQL statement
        with multiple parameter sets. It's optimized for bulk operations like inserting
        multiple records or updating multiple rows with different values in a non-blocking way.

        Args:
            sql: The SQL statement to execute multiple times
            params_list: List of parameter tuples or dicts, each containing values for one execution
            options: Optional ExecutionOptions carrying the logging context

        Returns:
            QueryResult object containing total affected rows and execution duration.

        Raises:
            TypeConversionError: A parameter adapter or result adapter failed.
            ConnectionError: Connecting (explicitly or automatically) failed.
            IntegrityError: A constraint was violated.
            ConcurrencyError: A deadlock, lock wait, or serialization conflict won.
            QueryError: The statement or its bindings are invalid.
            TransactionError: The automatic commit failed after execution.
            DatabaseError: A backend-specific failure without a narrower category.

        Note:
            This method expects all parameters in params_list to be already database-compatible.
            It does not perform individual type conversion for each parameter set.
            The caller is responsible for ensuring parameters are properly formatted.
        """
        if options is None:
            options = ExecutionOptions(stmt_type=StatementType.DML)
        params_list = [unwrap_sensitive(params) for params in params_list]
        log_batch_start(self, sql, params_list, options)
        start_time = time.perf_counter()
        try:
            if not self._connection:
                await self.connect()
            cursor = await self._get_cursor()
            # Same advisory as the sync twin: one execution's scale.
            warn_statement_scale(
                self, sql, len(params_list[0]) if params_list else 0
            )
            await cursor.executemany(sql, params_list)
            await self._handle_auto_commit_if_needed()
            duration = time.perf_counter() - start_time
            log_batch_summary(self, sql, params_list, cursor.rowcount, duration, options)
            return QueryResult(affected_rows=cursor.rowcount, duration=duration)
        except Exception as e:
            log_execution_error(self, e, options)
            if isinstance(e, DatabaseError):
                raise
            await self._handle_execution_error(e)
            raise DatabaseError(str(e)) from e
