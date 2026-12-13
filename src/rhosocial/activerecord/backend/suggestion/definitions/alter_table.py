# src/rhosocial/activerecord/backend/suggestion/definitions/alter_table.py
"""The ALTER TABLE request, plan steps and answer.

A table is a graph, not only a set of columns.  This module names the objects
that graph is made of (:class:`TableObjectKind`) and the operation applied to
each one (:class:`TableObjectOperation`), then carries the changed slices for
one ALTER: columns, primary key, indexes, constraints, comments, sequences,
partition declaration and table options.

The vocabulary deliberately mirrors the CREATE/DROP pair: the same shapes
(``ColumnShape``, ``IndexShape``, ``ConstraintShape``, ``CommentShape``,
``GeneratedKeyRequest``, ``PartitionRequestBase``) describe the same objects, and
:class:`AlterStepRole` mirrors ``TableStepRole`` so a caller can report which
step failed.  No renderer and no SQL live here: a backend answers with
*existing* expression instances, or with a refusal that names the route it
recommends.

Every field is typed: a request or answer carrying a raw string where an enum
belongs is rejected at construction, not silently normalised.  That keeps a
caller from depending on a coercion the contract never promised.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, ClassVar, Optional, Tuple

from ...expression.objects import Table
from .change_plan import ChangePointFallback
from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .table_lifecycle import ConstraintKind, TableObjectOperation
from .table_plan import (
    FailurePolicy,
    SequenceDisposition,
    TableAdvisory,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


def _require_enum(value: Any, enum_type: type, field: str) -> None:
    """Reject a raw string or a foreign enum where *enum_type* is required."""
    if not isinstance(value, enum_type):
        raise TypeError(
            f"{field} must be a {enum_type.__name__}, got {type(value).__name__}"
        )


def _require_tuple(value: Any, field: str) -> None:
    """Reject a list where the contract requires an immutable tuple."""
    if not isinstance(value, tuple):
        raise TypeError(f"{field} must be a tuple, got {type(value).__name__}")


class AlterTableProperty(str, Enum):
    """The named properties an ALTER TABLE request may ask to have reported."""

    __str__ = str.__str__

    TABLE = "table"
    COLUMNS = "columns"
    PRIMARY_KEY = "primary_key"
    INDEXES = "indexes"
    CONSTRAINTS = "constraints"
    COMMENTS = "comments"
    SEQUENCES = "sequences"
    PARTITION = "partition"
    TABLE_OPTIONS = "table_options"
    ORDER = "order"
    TRANSACTIONAL = "transactional"


class CommentTarget(str, Enum):
    """Which object a comment change addresses."""

    __str__ = str.__str__

    TABLE = "table"
    COLUMN = "column"


class ColumnPositionKind(str, Enum):
    """Where a redefined column is placed."""

    __str__ = str.__str__

    FIRST = "first"
    AFTER = "after"


@dataclass(frozen=True)
class ColumnPosition:
    """A typed column position, never a string to be parsed.

    ``FIRST`` carries no neighbour; ``AFTER`` must name one.  Keeping the
    two facts as a value object means a formatter never sniffs the spelling of
    a free-form ``position`` string.
    """

    kind: ColumnPositionKind
    after: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.kind, ColumnPositionKind, "kind")
        if self.kind is ColumnPositionKind.AFTER and not self.after:
            raise ValueError("an AFTER column position needs the neighbour column")
        if self.kind is ColumnPositionKind.FIRST and self.after is not None:
            raise ValueError("FIRST cannot carry an AFTER neighbour")


class AlterStepRole(str, Enum):
    """What one step of an ALTER TABLE chain does.

    The order is a dependency order, not a preference: a dependent foreign key
    must go before the column it references, a column before the index built on
    it, and a generated key object either before (create) or after (drop) the
    table it belongs to.  ``REBUILD`` is the engine's own route for a change it
    cannot apply in place (SQLite's type change, for example).
    """

    __str__ = str.__str__

    DROP_DEPENDENT_CONSTRAINT = "drop_dependent_constraint"
    DROP_CONSTRAINT = "drop_constraint"
    DROP_INDEX = "drop_index"
    DROP_COLUMN = "drop_column"
    MODIFY_COLUMN = "modify_column"
    ADD_COLUMN = "add_column"
    RENAME_COLUMN = "rename_column"
    REORDER_COLUMN = "reorder_column"
    ADD_INDEX = "add_index"
    ADD_CONSTRAINT = "add_constraint"
    COMMENT = "comment"
    SEQUENCE_CREATE = "sequence_create"
    SEQUENCE_DROP = "sequence_drop"
    PARTITION_CHANGE = "partition_change"
    RENAME_TABLE = "rename_table"
    TABLE_OPTIONS = "table_options"
    REBUILD = "rebuild"


@dataclass(frozen=True)
class AlterStep:
    """One entry of an ordered ALTER TABLE plan.

    ``statement`` is the expression this backend supplies for the step.  A
    satisfying answer must supply it for every step it reports; a step without
    one is a reporting placeholder and is not executable.  ``target`` names the
    object the step addresses, so a failure report can say which object it
    belongs to.
    """

    role: AlterStepRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.role, AlterStepRole, "role")


@dataclass(frozen=True)
class ColumnChangeShape:
    """One column change, described by facts rather than SQL."""

    name: str
    operation: TableObjectOperation
    old_declaration: Optional[Any] = None
    new_declaration: Optional[Any] = None
    new_name: Optional[str] = None
    #: Typed placement for a positional reorder, when known.
    position: Optional[ColumnPosition] = None
    #: True when the change adds a NOT NULL column without a usable default;
    #: the DDL cannot run safely until a data plan fills the existing rows.
    needs_backfill: bool = False
    #: True when the new declaration may not be cast from the old value
    #: losslessly (narrowed precision, timezone, encoding).  Whether it really
    #: loses data is the backend's answer, not this flag's.
    data_change: bool = False

    def __post_init__(self) -> None:
        _require_enum(self.operation, TableObjectOperation, "operation")
        if not self.name:
            raise ValueError("a column change needs a column name")
        if self.operation is TableObjectOperation.RENAME and not self.new_name:
            raise ValueError("a column rename needs the target name")
        if self.position is not None and not isinstance(self.position, ColumnPosition):
            raise TypeError("position must be a ColumnPosition value")
        if not isinstance(self.needs_backfill, bool):
            raise TypeError("needs_backfill must be a bool")
        if not isinstance(self.data_change, bool):
            raise TypeError("data_change must be a bool")


@dataclass(frozen=True)
class IndexChangeShape:
    """One index change: its name, operation and declaration."""

    name: str
    operation: TableObjectOperation
    declaration: Optional[Any] = None
    old_declaration: Optional[Any] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.operation, TableObjectOperation, "operation")
        if not self.name:
            raise ValueError("an index change needs an index name")
        if self.operation is TableObjectOperation.RENAME and not self.new_name:
            raise ValueError("an index rename needs the target name")


@dataclass(frozen=True)
class ConstraintChangeShape:
    """One table-constraint change.

    ``kind`` separates the primary key (which is also carried on its own
    request field) from unique / check / foreign-key constraints.  ``references``
    names the foreign key's target as ``table(column, ...)``.
    """

    kind: ConstraintKind
    operation: TableObjectOperation
    name: Optional[str] = None
    columns: Tuple[str, ...] = ()
    references: Optional[str] = None
    declaration: Optional[Any] = None
    old_declaration: Optional[Any] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.kind, ConstraintKind, "kind")
        _require_enum(self.operation, TableObjectOperation, "operation")
        _require_tuple(self.columns, "columns")
        if self.operation is TableObjectOperation.RENAME and not self.new_name:
            raise ValueError("a constraint rename needs the target name")


@dataclass(frozen=True)
class CommentChangeShape:
    """One comment change on the table or one of its columns.

    ``clear=True`` states that the new declaration intentionally carries no
    comment.  A ``None`` text alone is *not* a clear: in a incremental request
    it may simply mean "not supplied here".
    """

    target: CommentTarget
    operation: TableObjectOperation
    column: Optional[str] = None
    old_text: Optional[str] = None
    new_text: Optional[str] = None
    clear: bool = False

    def __post_init__(self) -> None:
        _require_enum(self.target, CommentTarget, "target")
        _require_enum(self.operation, TableObjectOperation, "operation")
        if self.target is CommentTarget.COLUMN and not self.column:
            raise ValueError("a column comment change needs a column name")
        if self.clear and self.new_text is not None:
            raise ValueError("a cleared comment cannot also carry new text")
        if not isinstance(self.clear, bool):
            raise TypeError("clear must be a bool")


@dataclass(frozen=True)
class SequenceChangeShape:
    """One generated-key sequence change.

    A ``CREATE`` may leave ``name`` empty: the dialect's suggested name is used
    when it publishes one and the caller names it otherwise.  A ``DROP`` must
    name the sequence it drops.
    """

    operation: TableObjectOperation
    name: Optional[str] = None
    owned_by: Optional[str] = None
    declaration: Optional[Any] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.operation, TableObjectOperation, "operation")
        if self.operation is TableObjectOperation.DROP and not self.name:
            raise ValueError("a sequence drop needs a sequence name")
        if self.operation is TableObjectOperation.RENAME and not self.new_name:
            raise ValueError("a sequence rename needs the target name")


@dataclass(frozen=True)
class TableOptionsChangeShape:
    """A table-options change, carried as the two declarations and their names.

    The suggestion layer never interprets an option; it only reports which
    option groups changed so a backend can choose its own grammar (MySQL's
    ``ALTER TABLE ... ENGINE=``, a backend-specific statement, or a refusal).
    """

    old: Optional[Any] = None
    new: Optional[Any] = None
    changed: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_tuple(self.changed, "changed")


class DataMoveRole(str, Enum):
    """What one data-movement step does.

    Data movement is deliberately a separate vocabulary from the DDL steps:
    it has its own batching, restart and validation concerns, and a chain that
    copies rows cannot share the DDL plan's atomicity claim.
    """

    __str__ = str.__str__

    COPY = "copy"
    BACKFILL = "backfill"
    TRANSFORM = "transform"
    VALIDATE = "validate"
    CLEANUP = "cleanup"
    ARCHIVE = "archive"


@dataclass(frozen=True)
class DataMoveStep:
    """One entry of a data-movement plan.

    ``statement=None`` means the role is planned but no expression was supplied;
    the step is not executable as-is.  ``batch_size`` is the row budget for this step when
    the backend publishes one; it is not a promise that the step fits it.
    """

    role: DataMoveRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None
    batch_size: Optional[int] = None

    def __post_init__(self) -> None:
        _require_enum(self.role, DataMoveRole, "role")
        if self.batch_size is not None and (
            not isinstance(self.batch_size, int) or self.batch_size < 1
        ):
            raise ValueError("a data step batch size must be a positive int")


@dataclass(frozen=True)
class DataMovePlan:
    """The ordered data-movement plan behind a schema change.

    This is the placeholder the ALTER contract reserves for data movement.
    No backend protocol answers it yet: a backend either supplies the concrete
    copy/backfill statements it can render, or leaves ``data`` on the ALTER
    answer empty and points at ``AUTHORISED_PLAN`` / ``MIGRATION``.  An empty
    plan is not actionable; a plan that carries steps is.
    """

    steps: Tuple[DataMoveStep, ...] = ()
    idempotent: bool = False
    restartable: bool = False
    batch_limit: Optional[int] = None
    reason: str = ""

    def __post_init__(self) -> None:
        _require_tuple(self.steps, "steps")
        for step in self.steps:
            if not isinstance(step, DataMoveStep):
                raise TypeError("data steps must be DataMoveStep values")
        if self.batch_limit is not None and (
            not isinstance(self.batch_limit, int) or self.batch_limit < 1
        ):
            raise ValueError("a data plan batch limit must be a positive int")
        if not isinstance(self.idempotent, bool) or not isinstance(
            self.restartable, bool
        ):
            raise TypeError("idempotent and restartable must be bools")

    @property
    def is_actionable(self) -> bool:
        """True when the data plan carries at least one step."""
        return bool(self.steps)


@dataclass(frozen=True)
class TableRebuildPlan:
    """The engine's route for a change it cannot apply in place.

    A rebuild is a chain, not one statement: create the target shape (often
    under a temporary name), copy the data, drop the old table and rename the
    temporary one.  The steps are the backend's, and the caller applies them
    in order; ``reason`` explains why an in-place change was refused.

    ``data`` is the copy/validate/cleanup half.  When ``data_copy`` is true and
    ``data`` is empty the rebuild is planned but not executable: the caller
    must supply the data route or refuse, never silently drop the rows.
    """

    steps: Tuple[AlterStep, ...] = ()
    source: Optional[Any] = None
    target: Optional[Any] = None
    data_copy: bool = True
    data: Optional[DataMovePlan] = None
    reason: str = ""

    def __post_init__(self) -> None:
        _require_tuple(self.steps, "steps")
        for step in self.steps:
            if not isinstance(step, AlterStep):
                raise TypeError("rebuild steps must be AlterStep values")
        if not isinstance(self.data_copy, bool):
            raise TypeError("data_copy must be a bool")
        if self.data is not None and not isinstance(self.data, DataMovePlan):
            raise TypeError("data must be a DataMovePlan or None")
        if self.data is not None and not self.data.is_actionable:
            raise ValueError("a rebuild data plan must carry at least one step")

    @property
    def is_actionable(self) -> bool:
        """True when the rebuild chain carries at least one step."""
        return bool(self.steps)

    @property
    def is_complete(self) -> bool:
        """True when the rebuild can run without leaving the rows behind."""
        if not self.is_actionable:
            return False
        return not self.data_copy or self.data is not None


@dataclass(frozen=True)
class AlterTableRequest:
    """The facts-only ALTER TABLE request.

    At least one change must be present: an ALTER request with no changed
    object is a planning error, not a no-op answer.  ``requested`` names the
    properties whose reports the caller expects; a backend fills one report per
    requested name.
    """

    table: Any = None
    columns: Tuple[ColumnChangeShape, ...] = ()
    primary_key: Optional[ConstraintChangeShape] = None
    indexes: Tuple[IndexChangeShape, ...] = ()
    constraints: Tuple[ConstraintChangeShape, ...] = ()
    comments: Tuple[CommentChangeShape, ...] = ()
    sequences: Tuple[SequenceChangeShape, ...] = ()
    partition: Optional[Any] = None
    table_options: Optional[TableOptionsChangeShape] = None
    rename: Optional[str] = None
    requested: Tuple[AlterTableProperty, ...] = ()

    PROPERTIES: ClassVar[Tuple[AlterTableProperty, ...]] = (
        AlterTableProperty.TABLE,
        AlterTableProperty.COLUMNS,
        AlterTableProperty.PRIMARY_KEY,
        AlterTableProperty.INDEXES,
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.COMMENTS,
        AlterTableProperty.SEQUENCES,
        AlterTableProperty.PARTITION,
        AlterTableProperty.TABLE_OPTIONS,
        AlterTableProperty.ORDER,
        AlterTableProperty.TRANSACTIONAL,
    )

    def __post_init__(self) -> None:
        if self.table is not None and not isinstance(self.table, Table):
            raise TypeError(
                "table must be an expression Table reference, not a string or bare name"
            )
        _require_tuple(self.columns, "columns")
        _require_tuple(self.indexes, "indexes")
        _require_tuple(self.constraints, "constraints")
        _require_tuple(self.comments, "comments")
        _require_tuple(self.sequences, "sequences")
        _require_tuple(self.requested, "requested")
        for shape in self.columns:
            if not isinstance(shape, ColumnChangeShape):
                raise TypeError("columns must contain ColumnChangeShape values")
        for shape in self.indexes:
            if not isinstance(shape, IndexChangeShape):
                raise TypeError("indexes must contain IndexChangeShape values")
        for shape in self.constraints:
            if not isinstance(shape, ConstraintChangeShape):
                raise TypeError("constraints must contain ConstraintChangeShape values")
        for shape in self.comments:
            if not isinstance(shape, CommentChangeShape):
                raise TypeError("comments must contain CommentChangeShape values")
        for shape in self.sequences:
            if not isinstance(shape, SequenceChangeShape):
                raise TypeError("sequences must contain SequenceChangeShape values")
        if self.primary_key is not None and not isinstance(
            self.primary_key, ConstraintChangeShape
        ):
            raise TypeError("primary_key must be a ConstraintChangeShape")
        if self.table_options is not None and not isinstance(
            self.table_options, TableOptionsChangeShape
        ):
            raise TypeError("table_options must be a TableOptionsChangeShape")
        for item in self.requested:
            _require_enum(item, AlterTableProperty, "requested item")
        if self.rename is not None and not self.rename.strip():
            raise ValueError("a table rename needs a non-empty target name")
        if not self.has_changes:
            raise ValueError("an ALTER TABLE request must carry at least one change")

    @property
    def has_changes(self) -> bool:
        """Whether any object kind carries a change."""
        return bool(
            self.columns
            or self.primary_key is not None
            or self.indexes
            or self.constraints
            or self.comments
            or self.sequences
            or self.partition is not None
            or self.table_options is not None
            or self.rename
        )


@dataclass(frozen=True)
class AlterTableSuggestion:
    """The ALTER TABLE answer: a complete statement chain, or a refusal.

    A satisfying answer carries its executable expressions in ``statements``
    (``VALUED``).  ``ABSORBED`` means the change is already carried by another
    supplied expression; it never means that a later party will build the
    missing statements.  ``ABSENT`` is a refusal or "nothing to do"; a refusal
    must name at least one fallback route in ``alternatives`` and explain it in
    ``reason``.

    ``requires_data`` says the schema change cannot run safely without a data
    route (a NOT NULL backfill, a narrowing type change, a rebuild copy).
    ``data`` carries that route when the backend can render it.  A DDL plan
    marked ``requires_data`` without ``data`` is still actionable, but
    ``is_complete`` is false: the caller must not run it as if the rows were
    already handled.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    steps: Tuple[AlterStep, ...] = ()
    statements: Tuple["BaseExpression", ...] = ()
    ordered: bool = False
    failure_policy: FailurePolicy = FailurePolicy.STOP_AND_REPORT
    advisories: Tuple[TableAdvisory, ...] = ()
    alternatives: Tuple[ChangePointFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()
    rebuild: Optional[TableRebuildPlan] = None
    requires_data: bool = False
    data: Optional[DataMovePlan] = None
    sequence_dispositions: Tuple[Tuple[str, SequenceDisposition], ...] = ()

    def __post_init__(self) -> None:
        _require_enum(self.status, SuggestionAnswerStatus, "status")
        _require_enum(self.state, SuggestionValueState, "state")
        _require_tuple(self.steps, "steps")
        _require_tuple(self.statements, "statements")
        _require_tuple(self.advisories, "advisories")
        _require_tuple(self.alternatives, "alternatives")
        _require_tuple(self.property_reports, "property_reports")
        _require_tuple(self.sequence_dispositions, "sequence_dispositions")
        for step in self.steps:
            if not isinstance(step, AlterStep):
                raise TypeError("steps must contain AlterStep values")
        for item in self.advisories:
            _require_enum(item, TableAdvisory, "advisory")
        for item in self.alternatives:
            _require_enum(item, ChangePointFallback, "alternative")
        for report in self.property_reports:
            if not isinstance(report, SuggestionPropertyReport):
                raise TypeError(
                    "property_reports must contain SuggestionPropertyReport values"
                )
        for name, disposition in self.sequence_dispositions:
            if not isinstance(name, str):
                raise TypeError("sequence dispositions must name the sequence")
            _require_enum(disposition, SequenceDisposition, "sequence disposition")
        if not isinstance(self.ordered, bool) or not isinstance(
            self.requires_data, bool
        ):
            raise TypeError("ordered and requires_data must be bools")
        if (
            self.status is SuggestionAnswerStatus.SATISFIED
            and self.state is SuggestionValueState.VALUED
            and not self.statements
        ):
            raise ValueError(
                "a valued ALTER answer must carry its statement chain"
            )
        _require_enum(self.failure_policy, FailurePolicy, "failure_policy")
        if self.rebuild is not None and not isinstance(self.rebuild, TableRebuildPlan):
            raise TypeError("rebuild must be a TableRebuildPlan or None")
        if self.data is not None and not isinstance(self.data, DataMovePlan):
            raise TypeError("data must be a DataMovePlan or None")
        if self.state is SuggestionValueState.VALUED and not self.statements:
            raise ValueError("a valued alter suggestion must carry statements")
        if self.state is SuggestionValueState.ABSORBED and self.statements:
            raise ValueError("an absorbed alter suggestion must not carry statements")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused alter suggestion must be absent")
            if not self.alternatives:
                raise ValueError("a refused alter suggestion must name an alternative")
            if not self.reason:
                raise ValueError("a refused alter suggestion must explain the refusal")
        if self.state is SuggestionValueState.ABSENT and self.steps:
            raise ValueError("an absent alter suggestion must not carry steps")
        if self.data is not None and not self.data.is_actionable:
            raise ValueError("an alter data plan must carry at least one step")

    @property
    def is_actionable(self) -> bool:
        """Whether the answer carries an executable expression chain."""
        if self.state is SuggestionValueState.VALUED:
            return bool(self.statements)
        return False

    @property
    def missing_data(self) -> bool:
        """True when the schema change needs data and none was supplied."""
        return self.requires_data and self.data is None

    @property
    def is_complete(self) -> bool:
        """True when the DDL plan and its required data route are both present."""
        return self.is_actionable and not self.missing_data

    @property
    def step_roles(self) -> Tuple[AlterStepRole, ...]:
        """The plan's roles, in execution order."""
        return tuple(step.role for step in self.steps)

    def plan_or_none(self) -> Optional[Tuple[Any, ...]]:
        """The executable chain: statements when valued, otherwise ``None``."""
        if self.state is SuggestionValueState.VALUED:
            return self.statements
        return None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


# --------------------------------------------------------------------------- #
# Per-operation ALTER schema
#
# One operation, one request class, one protocol, one value class.  The
# aggregate :class:`AlterTableRequest` / :class:`AlterTableSuggestion` above
# stays as the legacy single-method contract; this half is what a backend
# implements per operation and what the resolution layer dispatches on.
# --------------------------------------------------------------------------- #


class AlterTableOperation(str, Enum):
    """The ALTER TABLE intents a caller can ask about.

    These are intent words.  A mechanism that happens to serve several intents
    (an index alter spelled as drop + create) stays inside the answer's step
    chain; it does not become an operation of its own.
    """

    __str__ = str.__str__

    # Columns.
    ADD_COLUMN = "add_column"
    DROP_COLUMN = "drop_column"
    RENAME_COLUMN = "rename_column"
    MODIFY_COLUMN = "modify_column"
    REORDER_COLUMN = "reorder_column"
    # Indexes.
    ADD_INDEX = "add_index"
    DROP_INDEX = "drop_index"
    RENAME_INDEX = "rename_index"
    # Constraints and the primary key.
    ADD_CONSTRAINT = "add_constraint"
    DROP_CONSTRAINT = "drop_constraint"
    RENAME_CONSTRAINT = "rename_constraint"
    ADD_PRIMARY_KEY = "add_primary_key"
    DROP_PRIMARY_KEY = "drop_primary_key"
    # Comments and sequences.
    COMMENT = "comment"
    CREATE_SEQUENCE = "create_sequence"
    DROP_SEQUENCE = "drop_sequence"
    ALTER_SEQUENCE = "alter_sequence"
    # Table level.
    PARTITION = "partition"
    TABLE_OPTIONS = "table_options"
    RENAME_TABLE = "rename_table"


#: Every operation's default report set.  A caller may narrow ``requested``;
#: a property is never reported unless it is declared in
#: :attr:`AlterRequestBase.PROPERTIES`.
_ALTER_DEFAULT_REQUESTED = {
    AlterTableOperation.ADD_COLUMN: (
        AlterTableProperty.COLUMNS,
        AlterTableProperty.ORDER,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.DROP_COLUMN: (
        AlterTableProperty.COLUMNS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.RENAME_COLUMN: (
        AlterTableProperty.COLUMNS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.MODIFY_COLUMN: (
        AlterTableProperty.COLUMNS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.REORDER_COLUMN: (
        AlterTableProperty.COLUMNS,
        AlterTableProperty.ORDER,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.ADD_INDEX: (
        AlterTableProperty.INDEXES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.DROP_INDEX: (
        AlterTableProperty.INDEXES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.RENAME_INDEX: (
        AlterTableProperty.INDEXES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.ADD_CONSTRAINT: (
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.DROP_CONSTRAINT: (
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.RENAME_CONSTRAINT: (
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.ADD_PRIMARY_KEY: (
        AlterTableProperty.PRIMARY_KEY,
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.DROP_PRIMARY_KEY: (
        AlterTableProperty.PRIMARY_KEY,
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.COMMENT: (
        AlterTableProperty.COMMENTS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.CREATE_SEQUENCE: (
        AlterTableProperty.SEQUENCES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.DROP_SEQUENCE: (
        AlterTableProperty.SEQUENCES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.ALTER_SEQUENCE: (
        AlterTableProperty.SEQUENCES,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.PARTITION: (
        AlterTableProperty.PARTITION,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.TABLE_OPTIONS: (
        AlterTableProperty.TABLE_OPTIONS,
        AlterTableProperty.TRANSACTIONAL,
    ),
    AlterTableOperation.RENAME_TABLE: (
        AlterTableProperty.TABLE,
        AlterTableProperty.TRANSACTIONAL,
    ),
}


@dataclass(frozen=True)
class AlterRequestBase:
    """The common shape of one ALTER operation's request.

    ``operation`` is the class's identity, not a writable field: every
    concrete request declares ``OPERATION`` and inherits the read-only
    projection.  A concrete request declares only the fields its operation
    actually reads.  ``requested`` names the properties the caller wants
    reported; an empty tuple means the operation's default report set, and a
    caller may narrow it but never add an undeclared property.
    """

    table: Any = None
    requested: Tuple[AlterTableProperty, ...] = ()

    #: The operation this request class asks about; set by every subclass.
    OPERATION: ClassVar[AlterTableOperation]
    #: The complete legal property vocabulary, in report order.
    PROPERTIES: ClassVar[Tuple[AlterTableProperty, ...]] = (
        AlterTableProperty.TABLE,
        AlterTableProperty.COLUMNS,
        AlterTableProperty.PRIMARY_KEY,
        AlterTableProperty.INDEXES,
        AlterTableProperty.CONSTRAINTS,
        AlterTableProperty.COMMENTS,
        AlterTableProperty.SEQUENCES,
        AlterTableProperty.PARTITION,
        AlterTableProperty.TABLE_OPTIONS,
        AlterTableProperty.ORDER,
        AlterTableProperty.TRANSACTIONAL,
    )

    def __post_init__(self) -> None:
        """Normalise the report names and reject undeclared properties."""
        if self.table is not None and not isinstance(self.table, Table):
            raise TypeError(
                "table must be an expression Table reference, not a string or bare name"
            )
        _require_tuple(self.requested, "requested")
        requested = tuple(AlterTableProperty(item) for item in self.requested)
        if not requested:
            requested = _ALTER_DEFAULT_REQUESTED[self.operation]
        undeclared = [item for item in requested if item not in self.PROPERTIES]
        if undeclared:
            raise ValueError(
                "alter request asked for undeclared properties: "
                + ", ".join(str(item) for item in undeclared)
            )
        object.__setattr__(self, "requested", requested)

    @property
    def operation(self) -> AlterTableOperation:
        """The operation this request is for, read from the class."""
        return type(self).OPERATION


def _require_name(value: Optional[str], field_name: str) -> None:
    """Reject an empty object name where the operation addresses one."""
    if not value or not str(value).strip():
        raise ValueError(f"{field_name} needs a non-empty name")


@dataclass(frozen=True)
class AlterAddColumnRequest(AlterRequestBase):
    """A request to add one column to an existing table."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.ADD_COLUMN
    declaration: Any = None
    position: Optional[ColumnPosition] = None
    if_not_exists: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.position is not None and not isinstance(self.position, ColumnPosition):
            raise TypeError("position must be a ColumnPosition value")
        if not isinstance(self.if_not_exists, bool):
            raise TypeError("if_not_exists must be a bool")


@dataclass(frozen=True)
class AlterDropColumnRequest(AlterRequestBase):
    """A request to drop one column."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.DROP_COLUMN
    name: Optional[str] = None
    if_exists: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        if not isinstance(self.if_exists, bool):
            raise TypeError("if_exists must be a bool")


@dataclass(frozen=True)
class AlterRenameColumnRequest(AlterRequestBase):
    """A request to rename one column."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.RENAME_COLUMN
    name: Optional[str] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        _require_name(self.new_name, "new_name")


@dataclass(frozen=True)
class AlterModifyColumnRequest(AlterRequestBase):
    """A request to change one column's declaration in place."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.MODIFY_COLUMN
    name: Optional[str] = None
    old_declaration: Any = None
    new_declaration: Any = None
    #: True when the change adds a NOT NULL column without a usable default.
    needs_backfill: bool = False
    #: True when the new declaration may not cast from the old value losslessly.
    data_change: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        if not isinstance(self.needs_backfill, bool) or not isinstance(self.data_change, bool):
            raise TypeError("needs_backfill and data_change must be bools")


@dataclass(frozen=True)
class AlterReorderColumnRequest(AlterRequestBase):
    """A request to move one column to a typed position."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.REORDER_COLUMN
    name: Optional[str] = None
    declaration: Any = None
    position: Optional[ColumnPosition] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        if self.position is not None and not isinstance(self.position, ColumnPosition):
            raise TypeError("position must be a ColumnPosition value")


@dataclass(frozen=True)
class AlterAddIndexRequest(AlterRequestBase):
    """A request to create one index."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.ADD_INDEX
    declaration: Any = None


@dataclass(frozen=True)
class AlterDropIndexRequest(AlterRequestBase):
    """A request to drop one index."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.DROP_INDEX
    name: Optional[str] = None
    if_exists: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        if not isinstance(self.if_exists, bool):
            raise TypeError("if_exists must be a bool")


@dataclass(frozen=True)
class AlterRenameIndexRequest(AlterRequestBase):
    """A request to rename one index."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.RENAME_INDEX
    name: Optional[str] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        _require_name(self.new_name, "new_name")


@dataclass(frozen=True)
class AlterAddConstraintRequest(AlterRequestBase):
    """A request to add one table constraint."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.ADD_CONSTRAINT
    declaration: Any = None


@dataclass(frozen=True)
class AlterDropConstraintRequest(AlterRequestBase):
    """A request to drop one table constraint."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.DROP_CONSTRAINT
    name: Optional[str] = None
    old_declaration: Any = None


@dataclass(frozen=True)
class AlterRenameConstraintRequest(AlterRequestBase):
    """A request to rename one table constraint."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.RENAME_CONSTRAINT
    name: Optional[str] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        _require_name(self.new_name, "new_name")


@dataclass(frozen=True)
class AlterAddPrimaryKeyRequest(AlterRequestBase):
    """A request to add the primary key."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.ADD_PRIMARY_KEY
    declaration: Any = None


@dataclass(frozen=True)
class AlterDropPrimaryKeyRequest(AlterRequestBase):
    """A request to drop the primary key."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.DROP_PRIMARY_KEY
    name: Optional[str] = None
    old_declaration: Any = None


@dataclass(frozen=True)
class AlterCommentRequest(AlterRequestBase):
    """A request to change or clear one comment.

    ``change`` is the verb (create / alter / drop) applied to the comment; it
    is deliberately not named ``operation``, which is the request's identity.
    """

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.COMMENT
    target: CommentTarget = CommentTarget.TABLE
    column: Optional[str] = None
    change: TableObjectOperation = TableObjectOperation.ALTER
    old_text: Optional[str] = None
    new_text: Optional[str] = None
    clear: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_enum(self.target, CommentTarget, "target")
        _require_enum(self.change, TableObjectOperation, "change")
        if self.target is CommentTarget.COLUMN and not self.column:
            raise ValueError("a column comment change needs a column name")
        if self.clear and self.new_text is not None:
            raise ValueError("a cleared comment cannot also carry new text")
        if not isinstance(self.clear, bool):
            raise TypeError("clear must be a bool")


@dataclass(frozen=True)
class AlterCreateSequenceRequest(AlterRequestBase):
    """A request to create a sequence."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.CREATE_SEQUENCE
    name: Optional[str] = None
    owned_by: Optional[str] = None


@dataclass(frozen=True)
class AlterDropSequenceRequest(AlterRequestBase):
    """A request to drop a sequence."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.DROP_SEQUENCE
    name: Optional[str] = None
    if_exists: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")
        if not isinstance(self.if_exists, bool):
            raise TypeError("if_exists must be a bool")


@dataclass(frozen=True)
class AlterAlterSequenceRequest(AlterRequestBase):
    """A request to change a sequence in place (or rename it)."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.ALTER_SEQUENCE
    name: Optional[str] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.name, "name")


@dataclass(frozen=True)
class AlterPartitionRequest(AlterRequestBase):
    """A request to maintain a table's partitioning.

    ``change`` is one of the existing :class:`PartitionRequestBase` values --
    the partition family is not duplicated here.
    """

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.PARTITION
    change: Any = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.change is not None:
            from .partition import PartitionRequestBase

            if not isinstance(self.change, PartitionRequestBase):
                raise TypeError("change must be a PartitionRequestBase value")


@dataclass(frozen=True)
class AlterTableOptionsRequest(AlterRequestBase):
    """A request to change table options."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.TABLE_OPTIONS
    new: Any = None
    old: Any = None


@dataclass(frozen=True)
class AlterRenameTableRequest(AlterRequestBase):
    """A request to rename the table."""

    OPERATION: ClassVar[AlterTableOperation] = AlterTableOperation.RENAME_TABLE
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_name(self.new_name, "new_name")


@dataclass(frozen=True)
class AlterSuggestionBase:
    """The shared shape of one ALTER operation's answer.

    ``steps`` is the ordered plan; ``statements`` is derived from it, so the
    backend's plan is the single source of the executable chain.  ``alternatives``
    names other ALTER operations that can answer the same intent, and
    ``fallbacks`` names non-ALTER routes (a migration, a rebuild, a separate
    statement).  A refusal is ``refused`` + ``absent`` with at least one of the
    two and a non-empty ``reason``.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    steps: Tuple[AlterStep, ...] = ()
    #: Other ALTER operations that can answer the same intent.
    alternatives: Tuple[AlterTableOperation, ...] = ()
    #: Routes outside ALTER (migration, rebuild, authorised plan, ...).
    fallbacks: Tuple[ChangePointFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()
    failure_policy: FailurePolicy = FailurePolicy.STOP_AND_REPORT
    advisories: Tuple[TableAdvisory, ...] = ()
    requires_data: bool = False
    rebuild: Optional[TableRebuildPlan] = None

    def __post_init__(self) -> None:
        """Normalise the closed vocabularies and enforce the value invariants."""
        object.__setattr__(self, "status", SuggestionAnswerStatus(self.status))
        object.__setattr__(self, "state", SuggestionValueState(self.state))
        steps = self.steps
        if steps is None:
            steps = ()
        elif not isinstance(steps, (list, tuple)):
            steps = (steps,)
        else:
            steps = tuple(steps)
        for step in steps:
            if not isinstance(step, AlterStep):
                raise TypeError("steps must contain AlterStep values")
        object.__setattr__(self, "steps", steps)
        object.__setattr__(
            self,
            "alternatives",
            tuple(AlterTableOperation(item) for item in self.alternatives or ()),
        )
        object.__setattr__(
            self,
            "fallbacks",
            tuple(ChangePointFallback(item) for item in self.fallbacks or ()),
        )
        object.__setattr__(self, "failure_policy", FailurePolicy(self.failure_policy))
        object.__setattr__(
            self, "advisories", tuple(TableAdvisory(item) for item in self.advisories or ())
        )
        for report in self.property_reports:
            if not isinstance(report, SuggestionPropertyReport):
                raise TypeError("property_reports must contain SuggestionPropertyReport values")
        if not isinstance(self.requires_data, bool):
            raise TypeError("requires_data must be a bool")
        if self.rebuild is not None and not isinstance(self.rebuild, TableRebuildPlan):
            raise TypeError("rebuild must be a TableRebuildPlan or None")

        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused alter suggestion must be absent")
            if not self.alternatives and not self.fallbacks:
                raise ValueError(
                    "a refused alter suggestion must name an alternative or a fallback"
                )
            if not self.reason:
                raise ValueError("a refused alter suggestion must explain the refusal")
        if self.state is SuggestionValueState.VALUED:
            if not steps:
                raise ValueError("a valued alter suggestion must carry at least one step")
            if any(step.statement is None for step in steps):
                raise ValueError("every step of a valued alter suggestion must carry a statement")
        elif any(step.statement is not None for step in steps):
            raise ValueError(f"a {self.state.value} alter suggestion must not carry statements")

    @property
    def statements(self) -> Tuple["BaseExpression", ...]:
        """The executable chain, derived from the ordered plan."""
        return tuple(step.statement for step in self.steps if step.statement is not None)

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete statement chain to apply."""
        return self.state is SuggestionValueState.VALUED

    @property
    def step_roles(self) -> Tuple[AlterStepRole, ...]:
        """The plan's roles, in execution order."""
        return tuple(step.role for step in self.steps)

    @property
    def missing_data(self) -> bool:
        """True when the schema change needs data and none was supplied."""
        return self.requires_data and self.rebuild is None

    @property
    def is_complete(self) -> bool:
        """True when the DDL plan and its required data route are both present."""
        return self.is_actionable and not self.missing_data

    def plan_or_none(self) -> Optional[Tuple["BaseExpression", ...]]:
        """The executable chain, or ``None`` for every non-valued state."""
        return self.statements if self.is_actionable else None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


@dataclass(frozen=True)
class AlterSuggestionResolution:
    """The resolution layer's structural view of one ALTER operation.

    ``implemented`` is ``False`` when the dialect does not implement the
    operation's protocol at all -- a structural skip, not an ``absent`` value.
    """

    implemented: bool
    answer: Optional[AlterSuggestionBase] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution must carry the backend answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("an unimplemented resolution must not carry an answer")


__all__ = [
    "AlterTableProperty",
    "CommentTarget",
    "ColumnPositionKind",
    "ColumnPosition",
    "AlterStepRole",
    "AlterStep",
    "ColumnChangeShape",
    "IndexChangeShape",
    "ConstraintChangeShape",
    "CommentChangeShape",
    "SequenceChangeShape",
    "TableOptionsChangeShape",
    "DataMoveRole",
    "DataMoveStep",
    "DataMovePlan",
    "TableRebuildPlan",
    "AlterTableRequest",
    "AlterTableSuggestion",
    "AlterTableOperation",
    "AlterRequestBase",
    "AlterAddColumnRequest",
    "AlterDropColumnRequest",
    "AlterRenameColumnRequest",
    "AlterModifyColumnRequest",
    "AlterReorderColumnRequest",
    "AlterAddIndexRequest",
    "AlterDropIndexRequest",
    "AlterRenameIndexRequest",
    "AlterAddConstraintRequest",
    "AlterDropConstraintRequest",
    "AlterRenameConstraintRequest",
    "AlterAddPrimaryKeyRequest",
    "AlterDropPrimaryKeyRequest",
    "AlterCommentRequest",
    "AlterCreateSequenceRequest",
    "AlterDropSequenceRequest",
    "AlterAlterSequenceRequest",
    "AlterPartitionRequest",
    "AlterTableOptionsRequest",
    "AlterRenameTableRequest",
    "AlterSuggestionBase",
    "AlterSuggestionResolution",
]
