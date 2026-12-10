# src/rhosocial/activerecord/backend/suggestion/definitions/alter_table.py
"""The ALTER TABLE request, plan steps and answer.

A table is a graph, not only a set of columns.  This module names the objects
that graph is made of (:class:`TableObjectKind`) and the operation applied to
each one (:class:`TableObjectOperation`), then carries the changed slices for
one ALTER: columns, primary key, indexes, constraints, comments, sequences,
partition declaration and table options.

The vocabulary deliberately mirrors the CREATE/DROP pair: the same shapes
(``ColumnShape``, ``IndexShape``, ``ConstraintShape``, ``CommentShape``,
``GeneratedKeyRequest``, ``PartitionRequest``) describe the same objects, and
:class:`AlterStepRole` mirrors ``TableStepRole`` so a consumer can report which
step failed.  No renderer and no SQL live here: a backend answers with
*existing* expression instances, or with a refusal that names the route it
recommends.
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

    ``statement=None`` means the role is planned but the consumer materialises
    the expression (the ActiveRecord side builds the column/constraint/index
    action from the declaration it already holds).  ``target`` names the object
    the step addresses, so a failure report can say which object it belongs to.
    """

    role: AlterStepRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "role", AlterStepRole(self.role))


@dataclass(frozen=True)
class ColumnChangeShape:
    """One column change, described by facts rather than SQL."""

    name: str
    operation: TableObjectOperation
    old_declaration: Optional[Any] = None
    new_declaration: Optional[Any] = None
    new_name: Optional[str] = None
    #: ``FIRST`` / ``AFTER <column>`` for a positional reorder, when known.
    position: Optional[str] = None
    #: True when the change adds a NOT NULL column without a usable default;
    #: the DDL cannot run safely until a data plan fills the existing rows.
    needs_backfill: bool = False
    #: True when the new declaration may not be cast from the old value
    #: losslessly (narrowed precision, timezone, encoding).  Whether it really
    #: loses data is the backend's answer, not this flag's.
    data_change: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "operation", TableObjectOperation(self.operation))
        if not self.name:
            raise ValueError("a column change needs a column name")
        if self.operation is TableObjectOperation.RENAME and not self.new_name:
            raise ValueError("a column rename needs the target name")


@dataclass(frozen=True)
class IndexChangeShape:
    """One index change: its name, operation and declaration."""

    name: str
    operation: TableObjectOperation
    declaration: Optional[Any] = None
    old_declaration: Optional[Any] = None
    new_name: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "operation", TableObjectOperation(self.operation))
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
        object.__setattr__(self, "kind", ConstraintKind(self.kind))
        object.__setattr__(self, "operation", TableObjectOperation(self.operation))
        object.__setattr__(self, "columns", tuple(self.columns or ()))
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
        object.__setattr__(self, "target", CommentTarget(self.target))
        object.__setattr__(self, "operation", TableObjectOperation(self.operation))
        if self.target is CommentTarget.COLUMN and not self.column:
            raise ValueError("a column comment change needs a column name")
        if self.clear and self.new_text is not None:
            raise ValueError("a cleared comment cannot also carry new text")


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
        object.__setattr__(self, "operation", TableObjectOperation(self.operation))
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
        object.__setattr__(self, "changed", tuple(self.changed or ()))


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

    ``statement=None`` means the role is planned but the consumer materialises
    the DML (the ActiveRecord side already holds the source/target tables and
    the column mapping).  ``batch_size`` is the row budget for this step when
    the backend publishes one; it is not a promise that the step fits it.
    """

    role: DataMoveRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None
    batch_size: Optional[int] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "role", DataMoveRole(self.role))
        if self.batch_size is not None and self.batch_size < 1:
            raise ValueError("a data step batch size must be positive")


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
        steps = self.steps
        if steps is None:
            steps = ()
        elif not isinstance(steps, (list, tuple)):
            steps = (steps,)
        else:
            steps = tuple(steps)
        object.__setattr__(self, "steps", steps)
        if self.batch_limit is not None and self.batch_limit < 1:
            raise ValueError("a data plan batch limit must be positive")

    @property
    def is_actionable(self) -> bool:
        """True when the data plan carries at least one step."""
        return bool(self.steps)


@dataclass(frozen=True)
class TableRebuildPlan:
    """The engine's route for a change it cannot apply in place.

    A rebuild is a chain, not one statement: create the target shape (often
    under a temporary name), copy the data, drop the old table and rename the
    temporary one.  The steps are the backend's, and the consumer applies them
    in order; ``reason`` explains why an in-place change was refused.

    ``data`` is the copy/validate/cleanup half.  When ``data_copy`` is true and
    ``data`` is empty the rebuild is planned but not executable: the consumer
    must supply the data route or refuse, never silently drop the rows.
    """

    steps: Tuple[AlterStep, ...] = ()
    source: Optional[Any] = None
    target: Optional[Any] = None
    data_copy: bool = True
    data: Optional[DataMovePlan] = None
    reason: str = ""

    def __post_init__(self) -> None:
        steps = self.steps
        if steps is None:
            steps = ()
        elif not isinstance(steps, (list, tuple)):
            steps = (steps,)
        else:
            steps = tuple(steps)
        object.__setattr__(self, "steps", steps)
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
        for name in (
            "columns",
            "indexes",
            "constraints",
            "comments",
            "sequences",
        ):
            value = getattr(self, name)
            object.__setattr__(self, name, tuple(value or ()))
        if self.primary_key is not None and not isinstance(self.primary_key, ConstraintChangeShape):
            raise TypeError("primary_key must be a ConstraintChangeShape")
        if self.rename is not None and not self.rename.strip():
            raise ValueError("a table rename needs a non-empty target name")
        object.__setattr__(
            self,
            "requested",
            tuple(self._normalise_requested(self.requested)),
        )
        if not self.has_changes:
            raise ValueError("an ALTER TABLE request must carry at least one change")

    @staticmethod
    def _normalise_requested(requested: Tuple[Any, ...]) -> Tuple[AlterTableProperty, ...]:
        allowed = {str(item): item for item in AlterTableRequest.PROPERTIES}
        normalised = []
        for item in requested or ():
            if isinstance(item, AlterTableProperty):
                normalised.append(item)
                continue
            try:
                normalised.append(allowed[str(item)])
            except KeyError:
                raise ValueError(
                    f"AlterTableRequest does not declare the requested property {item!r}"
                ) from None
        return tuple(normalised)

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
    """The ALTER TABLE answer: an ordered step plan, or an explicit refusal.

    ``ABSORBED`` is the normal answer: the plan is carried by ``steps`` and the
    consumer materialises the statements from the declarations it holds.
    ``VALUED`` is a backend that builds every statement itself; the flat
    ``statements`` chain is then directly executable.  ``ABSENT`` is a refusal
    or "nothing to do"; a refusal must name at least one fallback route in
    ``alternatives`` and explain it in ``reason``.

    ``requires_data`` says the schema change cannot run safely without a data
    route (a NOT NULL backfill, a narrowing type change, a rebuild copy).
    ``data`` carries that route when the backend can render it.  A DDL plan
    marked ``requires_data`` without ``data`` is still actionable, but
    ``is_complete`` is false: the consumer must not run it as if the rows were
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
        object.__setattr__(self, "status", SuggestionAnswerStatus(self.status))
        object.__setattr__(self, "state", SuggestionValueState(self.state))
        object.__setattr__(self, "failure_policy", FailurePolicy(self.failure_policy))
        object.__setattr__(
            self,
            "steps",
            tuple(self.steps or ()),
        )
        statements = self.statements
        if statements is None:
            statements = ()
        elif not isinstance(statements, (list, tuple)):
            statements = (statements,)
        else:
            statements = tuple(statements)
        object.__setattr__(self, "statements", statements)
        object.__setattr__(
            self,
            "advisories",
            tuple(TableAdvisory(item) for item in self.advisories or ()),
        )
        object.__setattr__(
            self,
            "alternatives",
            tuple(ChangePointFallback(item) for item in self.alternatives or ()),
        )
        object.__setattr__(
            self,
            "sequence_dispositions",
            tuple(
                (name, SequenceDisposition(state))
                for name, state in self.sequence_dispositions or ()
            ),
        )
        if self.state is SuggestionValueState.VALUED and not statements:
            raise ValueError("a valued alter suggestion must carry statements")
        if self.state is SuggestionValueState.ABSORBED and statements:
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
        """Whether the answer carries a plan the consumer can apply."""
        if self.state is SuggestionValueState.VALUED:
            return bool(self.statements)
        if self.state is SuggestionValueState.ABSORBED:
            return bool(self.steps)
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
        """The plan to apply: statements when valued, steps when absorbed."""
        if self.state is SuggestionValueState.VALUED:
            return self.statements
        if self.state is SuggestionValueState.ABSORBED:
            return self.steps
        return None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


__all__ = [
    "AlterTableProperty",
    "CommentTarget",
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
]
