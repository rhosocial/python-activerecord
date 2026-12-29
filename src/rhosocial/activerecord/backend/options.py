# src/rhosocial/activerecord/backend/options.py
"""
This module defines classes for encapsulating execution options for the backend.
Using the Options pattern keeps method signatures clean and makes the API
extensible without introducing breaking changes.
"""

from dataclasses import dataclass, replace
from typing import Optional, Dict, Tuple, Type, List, Any, TYPE_CHECKING

from .expression import SQLPredicate
from .schema import StatementType
from .type_adapter import SQLTypeAdapter

if TYPE_CHECKING:
    from .expression import BaseExpression, OnConflictClause
    from ..logging.redaction import ParamMeta


@dataclass(frozen=True)
class LogContext:
    """Semantic context attached to one backend execution for logging.

    The backend owns the SQL text and the parameter values; this object tells
    it what the statement means without asking the caller to log the SQL a
    second time.

    Attributes:
        model: Model class (or its name) responsible for the execution.
        model_fqn: Optional fully qualified model name override.
        operation: Operation name such as ``select``, ``insert`` or ``count``.
        object_name: Logical table, view or procedure name.
        object_type: ``table``, ``view``, ``materialized_view`` or ``unknown``.
        schema: Schema name, when the backend knows it.
        database: Database or catalog name, when the backend knows it.
        param_meta: Metadata for positional query parameters.
        source: Query layer that produced the statement, such as
            ``active_query``, ``cte_query`` or ``set_operation``.
    """

    model: Optional[Any] = None
    model_fqn: Optional[str] = None
    operation: Optional[str] = None
    object_name: Optional[str] = None
    object_type: str = "table"
    schema: Optional[str] = None
    database: Optional[str] = None
    param_meta: Optional[Tuple["ParamMeta", ...]] = None
    source: Optional[str] = None


def derive_log_context(
    log_context: Optional[LogContext],
    *,
    operation: Optional[str] = None,
    object_name: Optional[str] = None,
    schema: Optional[str] = None,
) -> LogContext:
    """Fill in execution-time defaults without losing caller context."""
    if log_context is None:
        return LogContext(
            operation=operation,
            object_name=object_name,
            schema=schema,
        )

    return replace(
        log_context,
        operation=log_context.operation or operation,
        object_name=log_context.object_name or object_name,
        schema=log_context.schema or schema,
    )


@dataclass
class ExecutionOptions:
    """
    Encapsulates all options for a single, low-level backend execution.
    This object is the single source of truth for controlling how a query is
    executed and how its results are processed.
    """

    # Essential: The type of SQL statement being executed (DQL, DML, etc.).
    # This dictates key backend behavior, such as result set processing.
    stmt_type: StatementType

    # A dictionary mapping database column names to type adapters.
    # Used to convert database-native types back into Python types during
    # result set processing.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None

    # A dictionary for remapping column names from the database result set
    # to different field names in the final Python dictionary.
    column_mapping: Optional[Dict[str, str]] = None

    # Flag to indicate whether result set should be processed even for DML statements
    # This is useful for DML statements with RETURNING clauses.
    # None (the default) auto-detects: DQL, or any statement that produced a
    # result set (cursor.description is not None, e.g. DML with RETURNING).
    process_result_set: Optional[bool] = None

    # Structured logging context; SQL text and parameters remain the backend's
    # responsibility, the context only explains what the statement means.
    log_context: Optional[LogContext] = None


@dataclass
class InsertOptions:
    """Encapsulates all options for a high-level `insert` operation."""

    # The name of the table to insert into.
    table: str
    # A dictionary of column names to their new values (can be literals or expression objects).
    data: Dict[str, "BaseExpression"]

    # See ExecutionOptions for details on these result-processing parameters.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None
    column_mapping: Optional[Dict[str, str]] = None

    # If True, commits the transaction if one is not already active.
    auto_commit: Optional[bool] = True
    # The name of the primary key field. (Used by some backends for RETURNING emulation).
    primary_key: Optional[str] = None
    # Columns to include in the RETURNING clause.
    returning_columns: Optional[List[str]] = None
    # The decided conflict clause, when the model asked for one. The model
    # builds it from the dialect's suggestion; the backend only passes it to
    # the INSERT statement, it does not decide the conflict policy itself.
    on_conflict: Optional["OnConflictClause"] = None
    # Schema name for schema-qualified table references (e.g., schema_name.table).
    schema_name: Optional[str] = None
    # Structured logging context for the execution the backend will perform.
    log_context: Optional[LogContext] = None


@dataclass
class UpdateOptions:
    """Encapsulates all options for a high-level `update` operation."""

    # The name of the table to update.
    table: str
    # A dictionary of column names to their new values (can be literals or expression objects).
    data: Dict[str, "BaseExpression"]
    # The WHERE clause, as a structured SQLPredicate object.
    where: SQLPredicate

    # See ExecutionOptions for details on these result-processing parameters.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None
    column_mapping: Optional[Dict[str, str]] = None

    # If True, commits the transaction if not already active.
    auto_commit: bool = True
    # Columns to include in the RETURNING clause.
    returning_columns: Optional[List[str]] = None
    # Schema name for schema-qualified table references (e.g., schema_name.table).
    schema_name: Optional[str] = None
    # The name of the primary key column. (Used by backends that need to
    # exclude the PK from SET assignments, e.g. ClickHouse).
    primary_key: Optional[str] = None
    # Structured logging context for the execution the backend will perform.
    log_context: Optional[LogContext] = None


@dataclass
class BulkInsertOptions:
    """Encapsulates all options for a high-level `bulk_insert` operation."""

    # The name of the table to insert into.
    table: str
    # List of column names corresponding to each row's values.
    columns: List[str]
    # Multiple rows of data, each row is a list of expression objects or literal values.
    rows: List[List["BaseExpression"]]

    # See ExecutionOptions for details on these result-processing parameters.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None
    column_mapping: Optional[Dict[str, str]] = None

    # If True, commits the transaction if one is not already active.
    auto_commit: Optional[bool] = True
    # Columns to include in the RETURNING clause.
    returning_columns: Optional[List[str]] = None
    # The decided conflict clause; see ``InsertOptions.on_conflict``.
    on_conflict: Optional["OnConflictClause"] = None
    # Schema name for schema-qualified table references.
    schema_name: Optional[str] = None
    # The name of the primary key column. (Used by backends that generate ids).
    primary_key: Optional[str] = None
    # Structured logging context for the execution the backend will perform.
    log_context: Optional[LogContext] = None


@dataclass
class BulkUpdateOptions:
    """Encapsulates all options for a high-level `bulk_update` operation using CASE WHEN."""

    # The name of the table to update.
    table: str
    # The primary key column name used in CASE WHEN conditions.
    pk_column: str
    # List of primary key values (one per record).
    pk_values: List
    # Dict mapping field name to list of values (one per record, same order as pk_values).
    field_values: Dict[str, List]

    # See ExecutionOptions for details on these result-processing parameters.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None
    column_mapping: Optional[Dict[str, str]] = None

    # If True, commits the transaction if not already active.
    auto_commit: bool = True
    # Schema name for schema-qualified table references.
    schema_name: Optional[str] = None
    # Structured logging context for the execution the backend will perform.
    log_context: Optional[LogContext] = None


@dataclass
class DeleteOptions:
    """Encapsulates all options for a `delete` operation."""

    # The name of the table to delete from.
    table: str
    # The WHERE clause, as a structured SQLPredicate object.
    where: SQLPredicate

    # See ExecutionOptions for details on these result-processing parameters.
    column_adapters: Optional[Dict[str, Tuple[SQLTypeAdapter, Type]]] = None
    column_mapping: Optional[Dict[str, str]] = None

    # If True, commits the transaction if not already active.
    auto_commit: bool = True
    # Columns to include in the RETURNING clause.
    returning_columns: Optional[List[str]] = None
    # Schema name for schema-qualified table references (e.g., schema_name.table).
    schema_name: Optional[str] = None
    # Structured logging context for the execution the backend will perform.
    log_context: Optional[LogContext] = None
