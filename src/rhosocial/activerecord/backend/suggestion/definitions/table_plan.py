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
derivation layer builds the CREATE TABLE statement; the suggestion layer only
knows the shapes).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Optional, Tuple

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


@dataclass(frozen=True)
class TableStep:
    """One entry of an ordered table lifecycle plan.

    ``role`` is the step's place in the chain.  ``statement`` is the concrete
    expression when the answer already knows it; ``None`` means the consumer
    materialises it (the table statement is always built by the derivation
    layer).  ``target`` names the object the step addresses -- a dependent
    table/column, a constraint or a sequence -- so a report can say which
    object a failure belongs to.
    """

    role: TableStepRole
    statement: Optional["BaseExpression"] = None
    target: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "role", TableStepRole(self.role))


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
) -> Tuple[TableStep, ...]:
    """The declared CREATE order: key object, table, children, index/comment/constraints.

    Indexes and comments appear only where the layout says they are not
    inline; foreign keys come last, after every other constraint, because they
    are the only ones that can require the referenced table to exist first.
    """
    steps = []
    if generated_key_object is not None:
        steps.append(TableStep(TableStepRole.GENERATED_KEY_OBJECT, generated_key_object))
    steps.append(TableStep(TableStepRole.TABLE))
    steps.extend(
        TableStep(TableStepRole.PARTITION_CHILD) for _ in range(partition_child_count)
    )
    if not inline_index:
        steps.extend(TableStep(TableStepRole.INDEX) for _ in range(index_count))
    if not inline_comment:
        steps.extend(TableStep(TableStepRole.COMMENT) for _ in range(comment_count))
    steps.extend(TableStep(TableStepRole.CONSTRAINT) for _ in range(constraint_count))
    steps.extend(TableStep(TableStepRole.CONSTRAINT) for _ in range(foreign_key_count))
    return tuple(steps)


def drop_table_steps(
    *,
    dependent_constraints: Tuple[str, ...] = (),
    table_statement: Optional["BaseExpression"] = None,
    sequences: Tuple[Tuple[str, "BaseExpression"], ...] = (),
) -> Tuple[TableStep, ...]:
    """The declared DROP order: dependents, table, then sequences.

    It is the reverse of the create order: a constraint in another table must
    go before the table it references, and a sequence that outlives the table
    can only be dropped after it.
    """
    steps = [
        TableStep(TableStepRole.DEPENDENT_CONSTRAINT, target=target)
        for target in dependent_constraints
    ]
    steps.append(TableStep(TableStepRole.TABLE, table_statement))
    steps.extend(
        TableStep(TableStepRole.SEQUENCE, statement, target=name)
        for name, statement in sequences
    )
    return tuple(steps)


def generated_key_object(dialect, answer) -> Optional["BaseExpression"]:
    """The CREATE SEQUENCE a generated-key answer needs first, if any.

    A sequence plan without a name cannot be materialised -- the caller names
    it -- so no step is invented for it.
    """
    sequence = getattr(answer, "sequence", None)
    if sequence is None or not sequence.create or not sequence.name:
        return None
    from ...expression.objects import Sequence
    from ...expression.statements import CreateSequenceStatement

    return CreateSequenceStatement(
        dialect, Sequence(dialect, sequence.name), owned_by=sequence.owned_by
    )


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


def chain_advisories(
    transactional_ddl: bool, step_count: int
) -> Tuple[TableAdvisory, ...]:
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
    "TableStep",
    "create_table_steps",
    "drop_table_steps",
    "generated_key_object",
    "failure_policy",
    "chain_advisories",
]
