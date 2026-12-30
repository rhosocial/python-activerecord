# src/rhosocial/activerecord/backend/suggestion/definitions/table_plan.py
"""Step-role vocabulary shared by the CREATE TABLE / DROP TABLE suggestions.

A table suggestion answers with an ordered plan, not only a flat statement
list: each step names the *role* it plays so a consumer can tell a sequence
prelude from the table itself and from the foreign keys that must wait until
the table exists.  The plan is advisory where the engine cannot promise
atomicity: a non-transactional chain still runs, it just carries the warning
that it cannot be rolled back.

The roles are a closed vocabulary (rule: closed vocabularies are enums), and a
step may carry a statement, a target name, or both.  ``statement=None`` means
the role is planned but the statement is materialised by the consumer (the
derivation layer creates the CREATE TABLE statement; the suggestion layer only
knows the shapes).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional, Sequence, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


class TableStepRole(str, Enum):
    """What one step of a table lifecycle chain does.

    ``GENERATED_KEY_OBJECT`` is the sequence (or similar object) a generated
    key needs *before* the table exists; ``SEQUENCE`` is a sequence dropped
    *after* it.  ``DEPENDENT_CONSTRAINT`` addresses a constraint in another
    table that references this one.
    """

    __str__ = str.__str__

    GENERATED_KEY_OBJECT = "generated_key_object"
    TABLE = "table"
    PARTITION_CHILD = "partition_child"
    INDEX = "index"
    COMMENT = "comment"
    CONSTRAINT = "constraint"
    DEPENDENT_CONSTRAINT = "dependent_constraint"
    SEQUENCE = "sequence"


class FailurePolicy(str, Enum):
    """What a runner may promise when a step in the chain fails.

    ``ATOMIC`` is only claimable when DDL joins the surrounding transaction.
    ``STOP_AND_REPORT`` is the honest answer for a multi-step chain that cannot
    be rolled back: stop at the failure and report the steps already executed.
    ``SINGLE_STATEMENT`` is the one-step case, where there is nothing to report
    beyond the statement's own error.
    """

    __str__ = str.__str__

    ATOMIC = "atomic"
    STOP_AND_REPORT = "stop_and_report"
    SINGLE_STATEMENT = "single_statement"


class TableAdvisory(str, Enum):
    """Non-blocking warnings attached to a table lifecycle answer.

    An advisory never changes the answer: the chain is still returned and is
    still executable.  It tells the caller what the engine cannot promise.
    """

    __str__ = str.__str__

    NON_TRANSACTIONAL_CHAIN = "non_transactional_chain"
    EXTERNAL_INTERFERENCE = "external_interference"
    NO_SUCCESS_GUARANTEE = "no_success_guarantee"


class CreateTableFallback(str, Enum):
    """Routes a CREATE TABLE refusal or warning can point at."""

    __str__ = str.__str__

    SPLIT_LAYOUT = "split_layout"
    SEPARATE_SEQUENCE = "separate_sequence"
    IDENTITY_INSTEAD_OF_SEQUENCE = "identity_instead_of_sequence"
    ADD_FK_AFTER_LOAD = "add_fk_after_load"
    OMIT_INDEX = "omit_index"
    NEWER_VERSION = "newer_version"


class DropTableFallback(str, Enum):
    """Routes a DROP TABLE refusal or warning can point at."""

    __str__ = str.__str__

    CASCADE = "cascade"
    DROP_DEPENDENTS_FIRST = "drop_dependents_first"
    KEEP_SEQUENCE = "keep_sequence"
    DROP_SEQUENCE = "drop_sequence"
    IF_EXISTS = "if_exists"
    PURGE = "purge"


class SequenceDisposition(str, Enum):
    """What happens to one sequence when its table is dropped.

    The engine decides, never the model alone: a sequence owned by the
    table's column is dropped with it only where the engine implements that
    ownership; on most engines it survives.  A sequence with an owner outside
    this table is only dropped when that owner drops it explicitly.
    """

    __str__ = str.__str__

    DROPPED_WITH_TABLE = "dropped_with_table"
    KEPT = "kept"
    EXTERNAL_OWNER = "external_owner"


def normalise_alternatives(values: Any, family: type) -> Tuple[Any, ...]:
    """Normalise a fallback tuple to typed members.

    A value is read as a member of the family's own fallback enum first, then
    as the shared :class:`ChangePointFallback`, so a refusal can point at both
    a lifecycle route (``split_layout``) and a declaration problem
    (``supply_declaration``).  An unknown word is rejected rather than kept as
    a bare string: alternatives are a closed vocabulary the caller decides on.
    """
    from .change_plan import ChangePointFallback

    if values is None:
        return ()
    if not isinstance(values, (list, tuple)):
        values = (values,)
    normalised = []
    for item in values:
        if isinstance(item, (family, ChangePointFallback)):
            normalised.append(item)
            continue
        try:
            normalised.append(family(item))
            continue
        except ValueError:
            pass
        normalised.append(ChangePointFallback(item))
    return tuple(normalised)


@dataclass(frozen=True)
class TableStep:
    """One entry of an ordered table lifecycle plan.

    ``role`` is the step's place in the chain.  ``statement`` is the concrete
    expression when the answer already knows it; ``None`` means the consumer
    materialises it (the table statement is always created by the derivation
    layer).  ``target`` names the object the step addresses -- a dependent
    table/column, a constraint or a sequence -- so a report can say which
    object a failure belongs to.
    """

    role: TableStepRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "role", TableStepRole(self.role))


def _role_steps(
    role: TableStepRole,
    statements: Sequence[Optional["BaseExpression"]] = (),
    count: int = 0,
) -> list:
    """Steps for one role: materialised statements first, then placeholders.

    ``count`` is how many steps the request declared.  A statement beyond that
    count still becomes a step: a materialised chain must never be truncated
    by a stale count.
    """
    steps = [TableStep(role, statement) for statement in statements]
    steps.extend(TableStep(role) for _ in range(count - len(steps)))
    return steps


def create_table_steps(
    *,
    inline_index: bool,
    inline_comment: bool,
    index_count: int = 0,
    comment_count: int = 0,
    constraint_count: int = 0,
    foreign_key_count: int = 0,
    partition_child_count: int = 0,
    generated_key_object: Optional["BaseExpression"] = None,
    index_statements: Sequence["BaseExpression"] = (),
    comment_statements: Sequence["BaseExpression"] = (),
    constraint_statements: Sequence["BaseExpression"] = (),
    foreign_key_statements: Sequence["BaseExpression"] = (),
) -> Tuple[TableStep, ...]:
    """The declared CREATE order: key object, table, children, index/comment/constraints.

    Indexes and comments appear only where the layout says they are not
    inline; foreign keys come last, after every other constraint, because they
    are the only ones that can require the referenced table to exist first.

    The optional statement sequences materialise the matching steps.  A role
    with no statement sequence keeps the placeholder steps it had before, so a
    request that carries only shapes answers exactly as it used to.
    """
    steps = []
    if generated_key_object is not None:
        steps.append(TableStep(TableStepRole.GENERATED_KEY_OBJECT, generated_key_object))
    steps.append(TableStep(TableStepRole.TABLE))
    steps.extend(TableStep(TableStepRole.PARTITION_CHILD) for _ in range(partition_child_count))
    if not inline_index:
        steps.extend(_role_steps(TableStepRole.INDEX, index_statements, index_count))
    if not inline_comment:
        steps.extend(_role_steps(TableStepRole.COMMENT, comment_statements, comment_count))
    steps.extend(_role_steps(TableStepRole.CONSTRAINT, constraint_statements, constraint_count))
    steps.extend(_role_steps(TableStepRole.CONSTRAINT, foreign_key_statements, foreign_key_count))
    return tuple(steps)


def drop_table_steps(
    *,
    dependent_constraints: Tuple[str, ...] = (),
    dependent_statements: Sequence[Optional["BaseExpression"]] = (),
    table_statement: Optional["BaseExpression"] = None,
    sequences: Tuple[Tuple[str, "BaseExpression"], ...] = (),
) -> Tuple[TableStep, ...]:
    """The declared DROP order: dependents, table, then sequences.

    It is the reverse of the create order: a constraint in another table must
    go before the table it references, and a sequence that outlives the table
    can only be dropped after it.

    ``dependent_statements`` is parallel to ``dependent_constraints``; an
    entry of ``None`` (or a missing entry) keeps that step as the named target
    only -- an engine that cannot drop the constraint gets no invented SQL.
    """
    steps = []
    for position, target in enumerate(dependent_constraints):
        statement = dependent_statements[position] if position < len(dependent_statements) else None
        steps.append(TableStep(TableStepRole.DEPENDENT_CONSTRAINT, statement, target=target))
    steps.append(TableStep(TableStepRole.TABLE, table_statement))
    steps.extend(
        TableStep(TableStepRole.SEQUENCE, statement, target=name) for name, statement in sequences
    )
    return tuple(steps)


def dependent_constraint_statement(dialect: Any, identifier: str) -> Optional["BaseExpression"]:
    """The ``DROP CONSTRAINT`` statement for one inbound foreign key.

    An identifier is ``<referencing table>.<constraint address>``: the table is
    the ALTER TABLE target and the address is what the engine's ``DROP
    CONSTRAINT`` takes.  An engine that cannot drop constraints at all gets no
    statement -- the step still names the dependent object -- because inventing
    a different DDL would not remove the constraint.
    """
    table_name, separator, address = identifier.rpartition(".")
    if not separator or not table_name or not address:
        return None
    from ...dialect.protocols import ConstraintSupport

    if not isinstance(dialect, ConstraintSupport) or not dialect.supports_drop_constraint():
        return None
    from ...expression.objects import Table
    from ...expression.statements import AlterTableStatement, DropTableConstraintAction

    return AlterTableStatement(
        dialect,
        Table(dialect, table_name),
        DropTableConstraintAction(dialect, constraint_name=address),
    )


def dependent_constraint_statements(
    dialect: Any, identifiers: Sequence[str]
) -> Tuple[Optional["BaseExpression"], ...]:
    """One statement (or ``None``) per inbound foreign-key identifier."""
    return tuple(dependent_constraint_statement(dialect, item) for item in identifiers)


def sequence_dispositions(
    dialect: Any,
    owned_sequences: Sequence[str] = (),
    external_sequences: Sequence[str] = (),
) -> Tuple[Tuple[str, SequenceDisposition], ...]:
    """What happens to each sequence when the table is dropped.

    The answer is the engine's, not the model's: an owned sequence is dropped
    with the table only where the engine implements that ownership
    (``drops_owned_sequence_with_table``); otherwise it survives.  A sequence
    the caller marks external has an owner outside this table, so it is only
    dropped when it is dropped explicitly.
    """
    from ...dialect.protocols import DropSequenceSupport

    drops_owned = bool(
        isinstance(dialect, DropSequenceSupport) and dialect.drops_owned_sequence_with_table()
    )
    owned = SequenceDisposition.DROPPED_WITH_TABLE if drops_owned else SequenceDisposition.KEPT
    return tuple(
        [(name, owned) for name in owned_sequences]
        + [(name, SequenceDisposition.EXTERNAL_OWNER) for name in external_sequences]
    )


def create_index_statements(
    dialect: Any, table: Any, indexes: Sequence[Any]
) -> Tuple["BaseExpression", ...]:
    """CREATE INDEX for every index shape that carries its declaration.

    The declaration is the exact index the model declared; the summary fields
    alone would lose its type, partial condition, included columns and
    tablespace.  A shape without a declaration stays a plan placeholder.
    """
    from ...expression.bases import BaseExpression as Expression
    from ...expression.objects import Index
    from ...expression.statements import CreateIndexStatement

    statements = []
    for shape in indexes:
        declaration = shape.declaration
        if declaration is None:
            continue
        columns = [
            column if isinstance(column, str) else _bind(column, dialect)
            for column in declaration.columns
        ]
        where = declaration.partial_condition
        if callable(where) and not isinstance(where, Expression):
            where = where(dialect)
        if isinstance(where, Expression):
            where.dialect = dialect
        statements.append(
            CreateIndexStatement(
                dialect,
                index=Index(dialect, declaration.name),
                table=table,
                columns=columns,
                unique=declaration.unique,
                if_not_exists=declaration.if_not_exists,
                index_type=declaration.type,
                where=where,
                include=declaration.include_columns,
                tablespace=declaration.tablespace,
                concurrent=bool(declaration.concurrent),
            )
        )
    return tuple(statements)


def comment_statements(dialect: Any, table: Any, comments: Any) -> Tuple["BaseExpression", ...]:
    """The standalone COMMENT ON statements a comment shape describes.

    Only a known text becomes a statement.  ``comment=None`` would mean "clear
    the comment" to the expression, so a shape that merely knows a comment
    exists must not be formatted as one.
    """
    from ...expression.statements import CommentObjectType, CommentOnStatement

    statements = []
    if comments is None:
        return ()
    table_text = comments.table_text
    if comments.table and table_text is not None:
        statements.append(CommentOnStatement(dialect, CommentObjectType.TABLE, table, table_text))
    for column, text in zip(comments.columns, comments.column_texts):
        if text is not None:
            statements.append(
                CommentOnStatement(dialect, CommentObjectType.COLUMN, table, text, column=column)
            )
    return tuple(statements)


def add_constraint_statements(
    dialect: Any, table: Any, constraints: Sequence[Any]
) -> Tuple["BaseExpression", ...]:
    """``ALTER TABLE ... ADD CONSTRAINT`` for each table-constraint declaration."""
    from ...expression.statements import AddTableConstraintAction, AlterTableStatement

    return tuple(
        AlterTableStatement(dialect, table, AddTableConstraintAction(dialect, constraint))
        for constraint in constraints
    )


def constraint_step_statements(
    dialect: Any, table: Any, shapes: Sequence[Any]
) -> Tuple[Optional["BaseExpression"], ...]:
    """One materialised step per constraint shape, ``None`` when undeclared.

    The sequence stays parallel to *shapes*: a hole keeps its position so the
    n-th step still describes the n-th declared constraint.
    """
    statements: list = []
    for shape in shapes:
        declaration = shape.declaration
        if declaration is None:
            statements.append(None)
        else:
            statements.append(add_constraint_statements(dialect, table, (declaration,))[0])
    return tuple(statements)


def _bind(node: Any, dialect: Any) -> Any:
    from ...expression.bases import BaseExpression as Expression

    if isinstance(node, Expression):
        node.dialect = dialect
    return node


def generated_key_object(dialect, answer) -> Optional["BaseExpression"]:
    """The CREATE SEQUENCE a generated-key answer needs first, if any.

    A sequence plan without a name cannot be materialised -- the caller names
    it -- so no step is invented for it.
    """
    sequence = None if answer is None else answer.sequence
    if sequence is None or not sequence.create or not sequence.name:
        return None
    from ...expression.objects import Sequence
    from ...expression.statements import CreateSequenceStatement

    return CreateSequenceStatement(
        dialect, Sequence(dialect, sequence.name), owned_by=sequence.owned_by
    )


def dialect_transactional_ddl(dialect: Any) -> bool:
    """Whether *dialect* answers the transactional-DDL probe with True.

    Structural absence is not a false claim: a dialect that does not implement
    ``TransactionalDDLSupport`` is reported as non-transactional, exactly as a
    probe that answers ``False`` is.  The check is a protocol ``isinstance``,
    never an attribute probe.
    """
    from ...dialect.protocols import TransactionalDDLSupport

    if isinstance(dialect, TransactionalDDLSupport):
        return dialect.supports_transactional_ddl()
    return False


def failure_policy(transactional_ddl: bool, step_count: int) -> FailurePolicy:
    """The strongest promise a chain of *step_count* steps can make.

    Transactional DDL is the only case that may claim ``ATOMIC``; a chain that
    cannot roll back is either a single statement or a stop-and-report run.
    """
    if transactional_ddl:
        return FailurePolicy.ATOMIC
    if step_count <= 1:
        return FailurePolicy.SINGLE_STATEMENT
    return FailurePolicy.STOP_AND_REPORT


def chain_advisories(transactional_ddl: bool, step_count: int) -> Tuple[TableAdvisory, ...]:
    """Warn -- never refuse -- when a multi-step chain cannot roll back.

    The three advisories are the facts a caller needs before running it: no
    rollback, other sessions may see or change the half-applied schema, and
    success of the later steps is not guaranteed by the earlier ones.
    """
    if transactional_ddl or step_count <= 1:
        return ()
    return (
        TableAdvisory.NON_TRANSACTIONAL_CHAIN,
        TableAdvisory.EXTERNAL_INTERFERENCE,
        TableAdvisory.NO_SUCCESS_GUARANTEE,
    )


__all__ = [
    "TableStepRole",
    "FailurePolicy",
    "TableAdvisory",
    "CreateTableFallback",
    "DropTableFallback",
    "SequenceDisposition",
    "normalise_alternatives",
    "TableStep",
    "create_table_steps",
    "drop_table_steps",
    "dependent_constraint_statement",
    "dependent_constraint_statements",
    "sequence_dispositions",
    "create_index_statements",
    "comment_statements",
    "add_constraint_statements",
    "constraint_step_statements",
    "generated_key_object",
    "dialect_transactional_ddl",
    "failure_policy",
    "chain_advisories",
]
