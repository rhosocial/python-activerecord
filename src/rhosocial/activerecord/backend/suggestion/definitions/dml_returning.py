# src/rhosocial/activerecord/backend/suggestion/definitions/dml_returning.py
"""Value definitions for the DML-returning suggestion.

The suggestion answers how an INSERT hands the new record (or its generated
identity) back to the caller. It is a policy value, not a rendering instruction:
the dialect says which mechanism its version exposes, the ActiveRecord layer
chooses how to use it.

The request is the shared middle layer: every backend receives the same fields,
so the caller asks all dialects the same question. The dialect adds its own
version by reading ``self.version``; version must not travel in the request.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple


class ObjectKind(str, Enum):
    """The object an INSERT targets; a view is not assumed writable."""

    TABLE = "table"
    VIEW = "view"


class DMLOperation(str, Enum):
    """Which write statement asks for a result.

    The same dialect can answer differently per operation: PostgreSQL reads an
    INSERT row with ``RETURNING`` but a DELETE row only before the deletion
    unless the engine returns it.
    """

    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"


class ReturningMechanism(str, Enum):
    """How the new record or identity comes back."""

    RETURNING = "returning"
    OUTPUT = "output"
    RETURNING_INTO = "returning_into"
    LAST_INSERT_ID = "last_insert_id"
    FOLLOW_UP = "follow_up"
    NONE = "none"

    @property
    def is_immediate(self) -> bool:
        """Whether the result arrives with the write statement itself."""
        return self in (
            ReturningMechanism.RETURNING,
            ReturningMechanism.OUTPUT,
            ReturningMechanism.RETURNING_INTO,
        )


class ReturningResult(str, Enum):
    """The shape of the answer the caller receives."""

    ROW = "row"
    SCALAR = "scalar"
    NONE = "none"


class ReturningColumns(str, Enum):
    """Which columns the mechanism can return."""

    ANY = "any"
    PRIMARY_KEY_ONLY = "primary_key_only"
    NONE = "none"


class ReturningValueType(str, Enum):
    """The value kind a scalar mechanism can return."""

    ANY = "any"
    INTEGER = "integer"
    NONE = "none"


class ReturningScope(str, Enum):
    """How many affected rows the mechanism can answer for."""

    SINGLE = "single"
    PER_ROW = "per_row"
    FIRST_OF_BATCH = "first_of_batch"
    NONE = "none"


class BatchKeyLayout(str, Enum):
    """How a batch's generated keys relate to the one value the driver reports.

    A single reported id says nothing about the rest of the batch by itself.
    ``FROM_FIRST`` means the reported value is the batch's first key and the
    keys are consecutive, so ``first + i`` is the i-th key. ``FROM_LAST`` means
    the driver reports the batch's last key (SQLite's ``last_insert_rowid``),
    so the first key is ``last - (count - 1)``. ``NONE`` means the keys cannot
    be derived from that one value; no caller may invent them.
    """

    FROM_FIRST = "from_first"
    FROM_LAST = "from_last"
    NONE = "none"


class ReturningConsistency(str, Enum):
    """The consistency a follow-up read needs.

    ``SAME_TRANSACTION`` is the only usable form: the write and the read share
    one explicit transaction, and the read observes the version the write
    produced. A weaker guarantee cannot promise "the row you wrote", so a
    dialect that cannot provide it must answer with no follow-up at all.
    ``NONE`` is only for answers that carry no follow-up.
    """

    SAME_TRANSACTION = "same_transaction"

    NONE = "none"


class FollowUpLock(str, Enum):
    """Whether a follow-up read must take a row lock.

    ``ROW`` is required when the read happens **before** the write (the DELETE
    pre-read): without the lock another transaction can replace the row between
    the read and the delete. ``NONE`` covers reads after a write (the write
    itself holds the row until commit) and engines whose write transaction
    serialises the whole database.
    """

    NONE = "none"
    ROW = "row"


class FollowUpTiming(str, Enum):
    """When a follow-up read must run relative to the write.

    ``AFTER_WRITE`` reads the inserted/updated row by a key it now has.
    ``BEFORE_WRITE`` is the only honest way to capture a deleted row: once the
    DELETE commits, a later read cannot find it.
    """

    AFTER_WRITE = "after_write"
    BEFORE_WRITE = "before_write"


class FollowUpKeySource(str, Enum):
    """Which facts identify the row a follow-up read must fetch.

    ``PRIMARY_KEY`` uses the current primary-key values (after an INSERT they
    may have just been filled; after an UPDATE they are the new key).
    ``NATURAL_KEY`` uses the model's declared natural-key fields.
    ``WRITE_PREDICATE`` reuses the UPDATE/DELETE predicate; a DELETE pre-read
    uses it before the row disappears.
    """

    PRIMARY_KEY = "primary_key"
    NATURAL_KEY = "natural_key"
    WRITE_PREDICATE = "write_predicate"


@dataclass(frozen=True)
class FollowUpReadPlan:
    """How ActiveRecord executes a ``FOLLOW_UP`` read.

    This is a recipe, not SQL: the dialect states the timing, identifying key,
    column scope, batch scope and transaction requirement, and ActiveRecord
    builds the read with its own query builder.
    """

    timing: FollowUpTiming
    key_source: FollowUpKeySource
    columns: ReturningColumns
    scope: ReturningScope
    consistency: ReturningConsistency
    lock: FollowUpLock = FollowUpLock.NONE


def follow_up_read(
    key_source: FollowUpKeySource,
    *,
    timing: FollowUpTiming = FollowUpTiming.AFTER_WRITE,
    consistency: ReturningConsistency = ReturningConsistency.SAME_TRANSACTION,
    lock: FollowUpLock = FollowUpLock.NONE,
) -> FollowUpReadPlan:
    """Build the common single-row follow-up recipe.

    A follow-up read is always defined for one row; a caller that needs it for
    a batch runs it once per row (or folds the keys into an ``IN`` list).
    """
    return FollowUpReadPlan(
        timing=timing,
        key_source=key_source,
        columns=ReturningColumns.ANY,
        scope=ReturningScope.SINGLE,
        consistency=consistency,
        lock=lock,
    )


@dataclass(frozen=True)
class PrimaryKeyShape:
    """The primary key facts a suggestion may condition on.

    ``integer`` and ``database_generated`` are what qualify a key for a
    single-value identity mechanism such as ``last_insert_id``; a string key or
    a caller-supplied key cannot use it.
    """

    columns: Tuple[str, ...]
    integer: bool
    database_generated: bool


@dataclass(frozen=True)
class DMLReturningRequest:
    """The shared question every dialect answers.

    Only facts the ActiveRecord layer can supply uniformly belong here. Version,
    connection and SQL text do not: version lives on the dialect (``self``), the
    connection belongs to the backend, and the suggestion layer never renders
    SQL.
    """

    object_kind: ObjectKind
    primary_key: Optional[PrimaryKeyShape]
    natural_key: bool = False
    caller_key: bool = False
    bulk: bool = False
    operation: DMLOperation = DMLOperation.INSERT


@dataclass(frozen=True)
class DMLReturningSuggestion:
    """The one plan a dialect returns for the insert-return question.

    ``writable`` is separate from ``mechanism`` on purpose: a view may be
    refused outright, while a table may be writable yet have no way to hand the
    new record back.
    """

    writable: bool
    mechanism: ReturningMechanism
    result: ReturningResult
    columns: ReturningColumns
    value_type: ReturningValueType
    scope: ReturningScope
    consistency: ReturningConsistency
    follow_up: Optional[FollowUpReadPlan] = None
    batch_keys: BatchKeyLayout = BatchKeyLayout.NONE
    batch_key_step: int = 1
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[Any, ...] = ()

    @property
    def state(self) -> str:
        """``valued`` when a mechanism is named, ``absent`` when none is."""
        if self.mechanism is ReturningMechanism.NONE:
            return "absent"
        return "valued"

    def __post_init__(self) -> None:
        """A follow-up answer must carry the recipe that makes it executable."""
        if self.mechanism is ReturningMechanism.FOLLOW_UP and self.follow_up is None:
            raise ValueError("FOLLOW_UP requires a FollowUpReadPlan")
        if self.mechanism is not ReturningMechanism.FOLLOW_UP and self.follow_up is not None:
            raise ValueError("only FOLLOW_UP may carry a FollowUpReadPlan")
        if self.follow_up is not None and self.consistency is not ReturningConsistency.SAME_TRANSACTION:
            raise ValueError("FOLLOW_UP requires SAME_TRANSACTION; a weaker read cannot hand the row back")
        if self.batch_keys is not BatchKeyLayout.NONE and self.scope is not ReturningScope.FIRST_OF_BATCH:
            raise ValueError("batch key derivation is only meaningful for FIRST_OF_BATCH")
        if self.batch_key_step < 1:
            raise ValueError("batch_key_step must be positive")
        if self.batch_keys is BatchKeyLayout.NONE and self.batch_key_step != 1:
            raise ValueError("batch_key_step is only meaningful when a batch layout is declared")


__all__ = [
    "ObjectKind",
    "DMLOperation",
    "ReturningMechanism",
    "ReturningResult",
    "ReturningColumns",
    "ReturningValueType",
    "ReturningScope",
    "BatchKeyLayout",
    "ReturningConsistency",
    "FollowUpLock",
    "FollowUpTiming",
    "FollowUpKeySource",
    "FollowUpReadPlan",
    "follow_up_read",
    "PrimaryKeyShape",
    "DMLReturningRequest",
    "DMLReturningSuggestion",
]
