# src/rhosocial/activerecord/backend/expression/statements/dml.py
"""DML (Data Manipulation Language) statement expressions."""

import abc
from enum import Enum
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple, Union

from rhosocial.activerecord.backend.expression.objects.relation import Table
from rhosocial.activerecord.backend.expression.sources.relation import NamedRelationRef

from ...schema import StatementType
from ..bases.bases import BaseExpression, CategoryBase, SQLPredicate
from ..query_parts.query_parts import WhereClause
from ..sources.subquery import Subquery

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase
    from ..query_parts.partition_selection import PartitionSelection
    from ..query_parts.query_parts import JoinClause
    from ..sources.query_sources import (
        LateralExpression,
        SetOperation,
        TableFunctionExpression,
        ValuesExpression,
    )
    from .dql import QueryStatement


# region Merge Statement
class MergeActionType(str, Enum):
    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__
    """Represents the type of action to perform in a MERGE statement.

    ``DO_NOTHING`` exists because PostgreSQL's MERGE carries it in every
    branch. A dialect whose grammar has no such action refuses it through
    ``supports_merge_do_nothing`` rather than formatting a word it rejects.
    """

    UPDATE = "UPDATE"
    INSERT = "INSERT"
    DELETE = "DELETE"
    DO_NOTHING = "DO NOTHING"


class MergeAction(BaseExpression):
    """
    Represents a WHEN [NOT] MATCHED action clause within a MERGE statement.

    A DML clause node formatted through the dialect's ``format_merge_action``.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_merge_action"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        action_type: MergeActionType,
        assignments: Optional[Dict[str, "BaseExpression"]] = None,
        condition: Optional["SQLPredicate"] = None,
        matched: Optional[str] = None,
    ):
        super().__init__(dialect)
        self.action_type = action_type
        self.assignments = dict(assignments or {})
        self.condition = condition
        self.matched = matched


class MergeStatement(BaseExpression):
    """
    Represents a SQL MERGE statement conforming to SQL standard syntax.

    The MERGE statement performs conditional processing based on whether a row
    exists in the target table that matches the source row according to the ON condition.

    Basic syntax:
        MERGE INTO target_table
        USING source
        ON condition
        WHEN MATCHED THEN action
        WHEN NOT MATCHED THEN action
        [WHEN NOT MATCHED BY SOURCE THEN action];

    Example:
        # Simple merge: update if exists, insert if not
        merge = MergeStatement(
            dialect,
            target_table=Table(dialect, "products"),
            source=ValuesExpression(dialect, [(1, "Product A", 19.99)], "new_products", ["id", "name", "price"]),
            on_condition=Column(dialect, "id", "tgt") == Column(dialect, "id", "src"),
            when_matched=[
                MergeAction(
                    dialect, action_type=MergeActionType.UPDATE,
                    assignments={
                        "name": Column(dialect, "name", "src"),
                        "price": Column(dialect, "price", "src")
                    }
                )
            ],
            when_not_matched=[
                MergeAction(
                    dialect, action_type=MergeActionType.INSERT,
                    assignments={
                        "id": Column(dialect, "id", "src"),
                        "name": Column(dialect, "name", "src"),
                        "price": Column(dialect, "price", "src")
                    }
                )
            ]
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        target_table: "Table",
        source: Union[
            "Subquery",
            "NamedRelationRef",
            "ValuesExpression",
            "TableFunctionExpression",
            "LateralExpression",
        ],
        on_condition: "SQLPredicate",  # The main matching condition
        when_matched: Optional[List[MergeAction]] = None,  # WHEN MATCHED THEN ...
        when_not_matched: Optional[List[MergeAction]] = None,  # WHEN NOT MATCHED THEN ...
        when_not_matched_by_source: Optional[List[MergeAction]] = None,
        partition: Optional["PartitionSelection"] = None,
    ):  # WHEN NOT MATCHED BY SOURCE THEN ... (not supported by all DBs)
        super().__init__(dialect)
        self.target_table = target_table
        self.source = source
        self.on_condition = on_condition
        self.when_matched = list(when_matched or [])
        self.when_not_matched = list(when_not_matched or [])
        self.when_not_matched_by_source = list(when_not_matched_by_source or [])
        # The branch a WHEN clause belongs to is part of the node, collected
        # here at construction: formatting must not receive it as a separate
        # input, or the same action would format differently depending on who
        # called the formatter.
        for action in self.when_matched:
            action.matched = "WHEN MATCHED"
        for action in self.when_not_matched:
            action.matched = "WHEN NOT MATCHED"
        for action in self.when_not_matched_by_source:
            action.matched = "WHEN NOT MATCHED BY SOURCE"
        self.partition = partition

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_merge_statement"

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this merge expression."""
        return StatementType.MERGE


# endregion Merge Statement


class ReturningClause(BaseExpression):
    """
    Represents a RETURNING clause used in INSERT, UPDATE, and DELETE statements.

    The RETURNING clause allows retrieval of values from modified rows during
    DML operations, which is useful for obtaining auto-generated values, or
    for audit trails. The specific syntax and supported expressions may vary
    significantly between different SQL databases.

    This class follows the framework pattern of collecting parameters and
    delegating SQL generation to the specific dialect.

    Example Usage:
        # Basic RETURNING clause with columns
        returning_clause = ReturningClause(
            dialect,
            expressions=[Column(dialect, "id"), Column(dialect, "created_at")]
        )

        # RETURNING clause with computed expressions
        returning_clause = ReturningClause(
            dialect,
            expressions=[
                Column(dialect, "id"),
                FunctionCall(dialect, "NOW"),
                Parameter(dialect, "updated")  # Constant value
            ],
            alias="modified_rows"
        )

        # RETURNING * to return all columns
        returning_clause = ReturningClause(
            dialect,
            expressions=[AllColumnsWildcard(dialect)]
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        expressions: List["BaseExpression"],  # List of expressions to return
        alias: Optional[str] = None,  # Optional alias for the returning result
        output_into: Optional[Union["Table", Tuple[str, ...]]] = None,  # OUTPUT / RETURNING INTO target
    ):
        super().__init__(dialect)
        self.expressions = expressions or []
        self.alias = alias  # Optional alias for the returning clause
        if output_into is not None:
            if isinstance(output_into, Table):
                pass
            elif isinstance(output_into, tuple) and all(
                isinstance(name, str) and name.strip() for name in output_into
            ):
                pass
            else:
                raise TypeError(
                    "ReturningClause.output_into must be a Table or a tuple of "
                    f"bind-variable names, got {type(output_into).__name__}"
                )
        self.output_into = output_into  # OUTPUT/RETURNING INTO target (SQL Server / Oracle)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_returning_clause"


# region Delete Statement
class DeleteStatement(BaseExpression):
    """
    Represents an SQL DELETE statement, allowing removal of rows from a table.
    It supports specifying a target table, an optional FROM clause for joining
    with other tables or subqueries (behavior and supported sources may vary
    significantly across SQL dialects), a WHERE clause for filtering rows,
    a RETURNING clause, and backend-specific options.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        tables: Union["Table", List["Table"]],
        *,  # Enforce keyword-only arguments for optional parameters
        using: Optional[
            Union[
                "NamedRelationRef",
                "Subquery",
                "SetOperation",
                "JoinClause",
                List[
                    Union[
                        "NamedRelationRef",
                        "Subquery",
                        "SetOperation",
                        "JoinClause",
                        "ValuesExpression",
                        "TableFunctionExpression",
                        "LateralExpression",
                    ]
                ],
            ]
        ] = None,
        where: Optional[
            Union["SQLPredicate", "WhereClause"]
        ] = None,  # WHERE condition or clause object
        returning: Optional["ReturningClause"] = None,  # RETURNING clause object
        partition: Optional["PartitionSelection"] = None,  # partition selection object
    ):
        super().__init__(dialect)

        # A DELETE names the relations it removes from.  They are objects, not
        # spellings: the caller said which catalogue entries it meant, and each
        # one formats itself through its own ``format_*_object``.  The kind of
        # each entry is checked by the formatter that formats them.
        if isinstance(tables, list):
            if not tables:
                raise ValueError("Table list cannot be empty for a DELETE statement.")
            self.tables = list(tables)
        else:
            self.tables = [tables]

        self.using = using

        # Handle where parameter: accept either a predicate or a WhereClause object
        if where is not None:
            if isinstance(where, WhereClause):
                self.where = where  # Already a WhereClause object
            else:
                # Wrap a predicate in a WhereClause object
                self.where = WhereClause(dialect, condition=where)
        else:
            self.where = None

        self.returning = returning  # RETURNING clause object
        self.partition = partition  # partition selection object or None

    def validate(self, strict: bool = True) -> None:
        """Validate DeleteStatement parameters according to SQL standard.

        Args:
            strict: If True, perform strict validation that may impact performance.
                   If False, skip validation for performance optimization.

        Raises:
            TypeError: If validation fails with incorrect parameter types
            ValueError: If validation fails with invalid values
        """
        if not strict:
            return

        # Validate tables parameter (the constructor checked each entry's type)
        if not self.tables:
            raise ValueError("Tables cannot be empty for a DELETE statement.")

        # Validate using parameter
        if self.using is not None:
            # Check if it's one of the valid types using isinstance with type names
            valid_types = (str, NamedRelationRef, Subquery)
            if not isinstance(self.using, valid_types) and not isinstance(self.using, list):
                # For complex types, check their type names
                using_type_name = type(self.using).__name__
                valid_type_names = [
                    "SetOperation",
                    "JoinClause",
                    "ValuesExpression",
                    "TableFunctionExpression",
                    "LateralExpression",
                    "QueryStatement",
                ]
                if using_type_name not in valid_type_names:
                    raise TypeError(
                        f"using must be one of: str, NamedRelationRef, Subquery, SetOperation, "
                        f"JoinClause, list, ValuesExpression, TableFunctionExpression, "
                        f"LateralExpression, QueryStatement, got {type(self.using)}"
                    )

        # Validate where parameter
        if self.where is not None and not isinstance(self.where, (WhereClause, SQLPredicate)):
            raise TypeError(f"where must be WhereClause or SQLPredicate, got {type(self.where)}")

        # Validate returning parameter
        if self.returning is not None and not isinstance(self.returning, ReturningClause):
            raise TypeError(f"returning must be ReturningClause, got {type(self.returning)}")

        # Validate partition parameter
        if self.partition is not None:
            from ..query_parts.partition_selection import PartitionSelection

            if not isinstance(self.partition, PartitionSelection):
                raise TypeError(
                    f"partition must be PartitionSelection, got {type(self.partition)}"
                )

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_delete_statement"

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this delete expression."""
        return StatementType.DELETE


# endregion Delete Statement


# region Update Statement
class UpdateStatement(BaseExpression):
    """
    Represents an SQL UPDATE statement, allowing modification of existing rows
    in a table. It supports a target table, assignment of new values to columns,
    an optional FROM clause for joining with other tables or subqueries (behavior
    and supported sources may vary significantly across SQL dialects, e.g.,
    PostgreSQL offers a more flexible FROM than SQLite's more restrictive syntax),
    a WHERE clause for filtering rows, a RETURNING clause, and backend-specific options.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        table: "Table",
        assignments: Dict[str, "BaseExpression"],
        *,  # Enforce keyword-only arguments for optional parameters
        from_: Optional[
            Union[  # Optional FROM clause, compatible with various SQL dialects.
                # SQLite's UPDATE FROM is more restrictive, typically allowing only
                # a comma-separated list of table-or-subquery or a single JOIN clause.
                # More advanced SQL dialects (e.g., PostgreSQL) allow richer FROM sources.
                "NamedRelationRef",
                "Subquery",
                "SetOperation",
                "JoinClause",
                List[
                    Union[
                        "NamedRelationRef",
                        "Subquery",
                        "SetOperation",
                        "JoinClause",
                        "ValuesExpression",
                        "TableFunctionExpression",
                        "LateralExpression",
                    ]
                ],
            ]
        ] = None,
        where: Optional[
            Union["SQLPredicate", "WhereClause"]
        ] = None,  # WHERE condition or clause object
        returning: Optional["ReturningClause"] = None,  # RETURNING clause object
        partition: Optional["PartitionSelection"] = None,  # partition selection object
    ):
        super().__init__(dialect)

        # Validate assignments
        if not assignments:
            raise ValueError("Assignments cannot be empty for an UPDATE statement.")

        # The UPDATE names the relation it writes to; the FROM side is a set of
        # row sources and stays spelled in terms of NamedRelationRef.
        self.table = table
        self.assignments = assignments
        self.from_ = from_

        # Handle where parameter: accept either a predicate or a WhereClause object
        if where is not None:
            if isinstance(where, WhereClause):
                self.where = where  # Already a WhereClause object
            else:
                # Wrap a predicate in a WhereClause object
                self.where = WhereClause(dialect, condition=where)
        else:
            self.where = None

        self.returning = returning  # RETURNING clause object
        self.partition = partition  # partition selection object or None

    def validate(self, strict: bool = True) -> None:
        """Validate UpdateStatement parameters according to SQL standard.

        Args:
            strict: If True, perform strict validation that may impact performance.
                   If False, skip validation for performance optimization.

        Raises:
            TypeError: If validation fails with incorrect parameter types
        """
        if not strict:
            return

        # Note: The table parameter is checked by the constructor, so there is
        # nothing left to verify here.

        # Validate assignments parameter
        if not isinstance(self.assignments, dict):
            raise TypeError(f"assignments must be dict, got {type(self.assignments)}")

        # Validate from_ parameter
        if self.from_ is not None:
            # Check if it's one of the valid types using isinstance with type names
            valid_types = (str, NamedRelationRef, Subquery)
            if not isinstance(self.from_, valid_types) and not isinstance(self.from_, list):
                # For complex types, check their type names
                from_type_name = type(self.from_).__name__
                valid_type_names = [
                    "SetOperation",
                    "JoinClause",
                    "ValuesExpression",
                    "TableFunctionExpression",
                    "LateralExpression",
                ]
                if from_type_name not in valid_type_names:
                    raise TypeError(
                        f"from_ must be one of: str, NamedRelationRef, Subquery, SetOperation, "
                        f"JoinClause, list, ValuesExpression, TableFunctionExpression, "
                        f"LateralExpression, got {type(self.from_)}"
                    )

        # Validate where parameter
        if self.where is not None and not isinstance(self.where, (WhereClause, SQLPredicate)):
            raise TypeError(f"where must be WhereClause or SQLPredicate, got {type(self.where)}")

        # Validate returning parameter
        if self.returning is not None and not isinstance(self.returning, ReturningClause):
            raise TypeError(f"returning must be ReturningClause, got {type(self.returning)}")

        # Validate partition parameter
        if self.partition is not None:
            from ..query_parts.partition_selection import PartitionSelection

            if not isinstance(self.partition, PartitionSelection):
                raise TypeError(
                    f"partition must be PartitionSelection, got {type(self.partition)}"
                )

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_update_statement"

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this update expression."""
        return StatementType.UPDATE


# endregion Update Statement


# region Insert Statement
class InsertDataSource(CategoryBase, BaseExpression, abc.ABC):
    """
    Abstract base class for an INSERT statement's data source.
    Implementations represent the source of data, such as a VALUES clause,
    a SELECT query, or the DEFAULT VALUES keyword.

    **A source is a value object inside an expression tree, so it is a
    :class:`BaseExpression`** — the same standing every other value object in
    a tree has (``DataType``, ``TableExpression``, ``Parameter``). That is what
    gives it a serialization contract: ``get_params()`` reads the constructor
    signature and the serializer encodes any ``BaseExpression`` it finds, so a
    source survives ``serialize()`` / ``serialize_json()`` / ``serialize_xml()``
    and comes back as the same class. An ``InsertStatement`` holding a source
    is therefore portable, which is the whole point of an expression tree: the
    statement can be created once and sent to any dialect.

    It is deliberately *not* a standalone formatable: an INSERT's data source
    has no SQL of its own — ``VALUES (...), (...)``, a sub-select and
    ``DEFAULT VALUES`` are three different spellings chosen by the *statement*
    formatter, which dispatches on the source type
    (``format_insert_statement``). So no ``format_method`` is declared here and
    calling ``to_sql()`` on a source raises, exactly as for any expression that
    has not declared one. The tree formats through the enclosing INSERT.
    """

    def __init__(self, dialect: "SQLDialectBase"):
        super().__init__(dialect)


class ValuesSource(InsertDataSource):
    """
    Represents a data source from a VALUES clause, where values are provided
    as explicit expressions for insertion into a table.

    The `values_list` parameter defines the rows of data to be inserted.
    Each element in `values_list` is itself a list, representing a single row,
    and each element within a row list must be an expression.

    Currently, the type hint for these expressions is `BaseExpression`.
    This generic type allows for various expression types (e.g., `Parameter`, `Column`,
    scalar `QueryStatement` as subqueries) to be used as values.
    It is a pragmatic choice given the current stage of framework development.

    However, it's important to note that statement-level expressions (such as
    `InsertStatement`, `UpdateStatement`, `DeleteStatement`, or non-scalar `QueryStatement`)
    are *not* valid elements within `values_list`. These are complete SQL statements
    and do not represent a single value or expression suitable for a `VALUES` clause.

    In future iterations, as the framework matures, the type hint may be refined
    to a more specific `Union` of supported `BaseExpression` derived classes
    (e.g., `Union[Parameter, Column, ScalarSubquery]`) to provide stricter type checking
    and clearer developer guidance on what constitutes a valid value expression.
    """

    def __init__(self, dialect: "SQLDialectBase", values_list: List[List["BaseExpression"]]):
        super().__init__(dialect)
        if not values_list or not all(isinstance(row, list) for row in values_list):
            raise ValueError("'values_list' must be a non-empty list of lists.")
        if len({len(row) for row in values_list}) > 1:
            raise ValueError("All rows in 'values_list' must have the same number of columns.")
        self.values_list = values_list

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_insert_values_source"


class SelectSource(InsertDataSource):
    """Represents a data source from a SELECT subquery."""

    def __init__(self, dialect: "SQLDialectBase", select_query: "QueryStatement"):
        super().__init__(dialect)
        self.select_query = select_query

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_insert_select_source"


class DefaultValuesSource(InsertDataSource):
    """Represents the DEFAULT VALUES data source."""

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_insert_default_values_source"


class OnConflictClause(BaseExpression):
    """
    Represents an ON CONFLICT clause for "upsert" operations, supporting
    both DO NOTHING and DO UPDATE actions.

    ``conflict_target=None`` is a meaningful value, not a missing one: the
    clause then fires on any uniqueness violation (PostgreSQL's target-less
    DO NOTHING, MySQL's ON DUPLICATE KEY). It is listed in
    ``NULLABLE_REQUIRED`` so the format-time completeness check lets it
    through while still rejecting the other required fields when absent.

    ``conflict_target_where`` is the *index predicate* of a partial unique
    index, not the update-branch guard: PostgreSQL and SQLite require it to
    infer the index, and it precedes the action. ``update_where`` stays a
    guard on the update branch and follows ``DO UPDATE SET``.

    ``conflict_constraint`` names a unique constraint instead of a column list
    (PostgreSQL's ``ON CONFLICT ON CONSTRAINT``); it is mutually exclusive
    with ``conflict_target`` and carries no index predicate of its own.
    """

    NULLABLE_REQUIRED = frozenset({"conflict_target"})

    def __init__(
        self,
        dialect: "SQLDialectBase",
        conflict_target: Optional[List[Union[str, "BaseExpression"]]],
        *,
        do_nothing: bool = False,
        update_assignments: Optional[Dict[str, "BaseExpression"]] = None,
        update_where: Optional["SQLPredicate"] = None,
        conflict_target_where: Optional["SQLPredicate"] = None,
        conflict_constraint: Optional[str] = None,
    ):
        super().__init__(dialect)
        if do_nothing and (update_assignments is not None):
            raise ValueError(
                "Cannot specify both 'do_nothing=True' and 'update_assignments' for ON CONFLICT."
            )
        if not do_nothing and update_assignments is None:
            raise ValueError(
                "Must specify either 'do_nothing=True' or 'update_assignments' for ON CONFLICT."
            )
        if conflict_constraint and conflict_target:
            raise ValueError(
                "Cannot specify both 'conflict_constraint' and 'conflict_target' for ON CONFLICT."
            )
        if conflict_target_where is not None and not conflict_target:
            raise ValueError(
                "An index predicate needs a conflict target column list; a named "
                "constraint already carries its own definition."
            )

        self.conflict_target = conflict_target
        self.do_nothing = do_nothing
        self.update_assignments = update_assignments
        self.update_where = update_where
        self.conflict_target_where = conflict_target_where
        self.conflict_constraint = conflict_constraint

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_on_conflict_clause"


class InsertStatement(BaseExpression):
    """
    Represents a structured INSERT statement, supporting various data sources,
    upsert logic (single or multiple ON CONFLICT clauses), and RETURNING clauses.

    ``or_replace`` and ``or_ignore`` are SQLite's INSERT spellings (``INSERT OR
    REPLACE`` / ``INSERT OR IGNORE``). They are declared here, defaulting to
    ``False``, so the dialects that spell them read a declared field instead of
    probing for an attribute that only a caller who assigned it by hand would
    have provided -- which made the feature unreachable. A dialect that spells
    neither ignores both fields.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        into: "Table",
        source: InsertDataSource,
        columns: Optional[List[str]] = None,
        *,
        on_conflict: Optional[Union[OnConflictClause, List[OnConflictClause]]] = None,
        returning: Optional[
            "ReturningClause"
        ] = None,  # Using ReturningClause instead of list of expressions
        or_replace: bool = False,
        or_ignore: bool = False,
        partition: Optional["PartitionSelection"] = None,
    ):
        super().__init__(dialect)

        self.into = into
        self.source = source
        self.columns = columns
        self.on_conflict = self._normalize_on_conflict(on_conflict)
        self.returning = returning  # ReturningClause object or None
        self.or_replace = or_replace
        self.or_ignore = or_ignore
        self.partition = partition

        if self.or_replace and self.or_ignore:
            raise ValueError("Cannot specify both 'or_replace' and 'or_ignore'.")
        if (self.or_replace or self.or_ignore) and self.on_conflict:
            raise ValueError(
                "Cannot use 'or_replace'/'or_ignore' together with 'on_conflict'. "
                "Use either the SQLite-specific OR REPLACE/IGNORE syntax or the "
                "standard ON CONFLICT clause, but not both."
            )

        # Perform validation
        # 1. First, check if on_conflict is used with a valid source
        if self.on_conflict and not isinstance(source, (ValuesSource, SelectSource)):
            raise ValueError("'on_conflict' is only supported for 'VALUES' or 'SELECT' sources.")

        # 2. Then, check for other misuses of DefaultValuesSource
        if isinstance(source, DefaultValuesSource) and columns:
            raise ValueError("'DEFAULT VALUES' source cannot be used with 'columns'.")

    def check_dialect(self, dialect: "SQLDialectBase") -> None:
        """Refuse a modifier the dialect cannot spell.

        ``or_replace`` / ``or_ignore`` are spellings of a semantic: replacing
        or ignoring a conflicting row is not what a plain ``INSERT`` does. A
        dialect that formats neither would silently change the statement's
        meaning, so the node refuses here -- once, for every backend, whether
        or not that backend overrides the insert formatter.
        """
        from ...dialect.exceptions import UnsupportedFeatureError
        from ...dialect.protocols.query.insert_or_clause import InsertOrClauseSupport

        if not (self.or_replace or self.or_ignore):
            return
        modifier = "INSERT OR REPLACE" if self.or_replace else "INSERT OR IGNORE"
        support = dialect if isinstance(dialect, InsertOrClauseSupport) else None
        supported = bool(
            support is not None
            and (
                support.supports_insert_or_replace()
                if self.or_replace
                else support.supports_insert_or_ignore()
            )
        )
        if supported:
            return
        raise UnsupportedFeatureError(
            dialect.name,
            modifier,
            suggestion=(
                "Use OnConflictClause for the portable "
                "insert-if-absent / upsert form."
            ),
        )

    @staticmethod
    def _normalize_on_conflict(
        on_conflict: Optional[Union[OnConflictClause, List[OnConflictClause]]],
    ) -> Optional[List[OnConflictClause]]:
        """Normalize a single clause or list of clauses into a list (or None)."""
        if on_conflict is None:
            return None
        if isinstance(on_conflict, OnConflictClause):
            return [on_conflict]
        if not isinstance(on_conflict, list):
            raise TypeError(
                f"on_conflict must be OnConflictClause or list of OnConflictClause, "
                f"got {type(on_conflict)}"
            )
        for idx, item in enumerate(on_conflict):
            if not isinstance(item, OnConflictClause):
                raise TypeError(f"on_conflict[{idx}] must be OnConflictClause, got {type(item)}")
        return on_conflict

    def validate(self, strict: bool = True) -> None:
        """Validate InsertStatement parameters according to SQL standard.

        Args:
            strict: If True, perform strict validation that may impact performance.
                   If False, skip validation for performance optimization.

        Raises:
            TypeError: If validation fails with incorrect parameter types
        """
        if not strict:
            return

        # Note: The into parameter is checked by the constructor, so there is
        # nothing left to verify here.

        # Validate source parameter
        if not isinstance(self.source, InsertDataSource):
            raise TypeError(f"source must be InsertDataSource, got {type(self.source)}")

        # Validate columns parameter
        if self.columns is not None and not isinstance(self.columns, list):
            raise TypeError(f"columns must be list of strings or None, got {type(self.columns)}")

        # Validate on_conflict parameter
        if self.on_conflict is not None:
            if not isinstance(self.on_conflict, list):
                raise TypeError(
                    f"on_conflict must be OnConflictClause or list, got {type(self.on_conflict)}"
                )
            for idx, item in enumerate(self.on_conflict):
                if not isinstance(item, OnConflictClause):
                    raise TypeError(
                        f"on_conflict[{idx}] must be OnConflictClause, got {type(item)}"
                    )

        # Validate returning parameter
        if self.returning is not None and not isinstance(self.returning, ReturningClause):
            raise TypeError(f"returning must be ReturningClause, got {type(self.returning)}")

        # Validate partition parameter
        if self.partition is not None:
            from ..query_parts.partition_selection import PartitionSelection

            if not isinstance(self.partition, PartitionSelection):
                raise TypeError(
                    f"partition must be PartitionSelection, got {type(self.partition)}"
                )

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_insert_statement"

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this insert expression."""
        return StatementType.INSERT


# endregion Insert Statement
