# src/rhosocial/activerecord/backend/suggestion/definitions/dml_returning.py
"""Value definitions for the DML-returning suggestion.

The suggestion answers how an INSERT hands the new record (or its generated
identity) back to the caller. It is a policy value, not a formatting instruction:
the dialect says which mechanism its version exposes, the ActiveRecord layer
chooses how to use it.

The request is the shared middle layer: every backend receives the same fields,
so the caller asks all dialects the same question. The dialect adds its own
version by reading ``self.version``; version must not travel in the request.

Only the *kind* of answer lives here. Which words an engine uses -- ``RETURNING``,
``OUTPUT``, ``RETURNING INTO``, a session identity function -- are spelling and
belong to the formatter or the driver, not to this value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple


class ObjectKind(str, Enum):
    """The object an INSERT targets; a view is not assumed writable."""

    TABLE = "table"
    VIEW = "view"


class DMLReturningFallback(str, Enum):
    """The mechanism kinds a DML-return refusal can point at.

    ``alternatives`` names the kind of route the caller can take instead; the
    words stay in ``reason``.
    """

    __str__ = str.__str__

    #: Write through a writable object (the view's base table, a plain table).
    WRITABLE_OBJECT = "writable_object"
    #: Supply a key the read-back route can use.
    SUPPLY_KEY = "supply_key"
    #: A newer server version offers the route.
    NEWER_VERSION = "newer_version"
    #: Read the row back in a separate statement.
    FOLLOW_UP_READ = "follow_up_read"
    #: Retry the operation one row at a time.
    ROW_AT_A_TIME = "row_at_a_time"
    #: The engine offers a different clause for the same intent.
    OTHER_CLAUSE = "other_clause"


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
    """When the new record or identity comes back, not how it is spelled.

    ``IMMEDIATE`` means the write statement itself carries the answer -- a
    result row, a result set, or the driver's reported identity. The dialect's
    formatter/driver decides the words; the shape is in ``result`` and
    ``columns``. ``FOLLOW_UP`` means the row must be read afterwards in the same
    transaction. ``NONE`` means the write cannot hand anything back.
    """

    IMMEDIATE = "immediate"
    FOLLOW_UP = "follow_up"
    NONE = "none"

    @property
    def is_immediate(self) -> bool:
        """Whether the result arrives with the write statement itself."""
        return self is ReturningMechanism.IMMEDIATE


class ReturningResult(str, Enum):
    """The shape of the answer the caller receives."""

    ROW = "row"
    SCALAR = "scalar"
    NONE = "none"


class ReturningColumns(str, Enum):
    """Which columns the mechanism can return.

    ``KEY_ONLY`` means the driver reports only the key, not a full row; it is
    what distinguishes a scalar identity answer from an ordinary returning row.
    """

    ANY = "any"
    KEY_ONLY = "key_only"
    NONE = "none"


class ReturningScope(str, Enum):
    """How many affected rows the mechanism can answer for.

    ``BATCH_SCALAR`` means one reported value stands for the whole batch; how
    the remaining keys follow from it is ``BatchKeyLayout``, not a naming hint.
    """

    SINGLE = "single"
    PER_ROW = "per_row"
    BATCH_SCALAR = "batch_scalar"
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

    This is a recipe, not SQL: the dialect states the timing, the identifying
    key and the lock, and ActiveRecord constructs the read with its own query
    object. The read always runs in the same transaction as the write -- that
    is what ``FOLLOW_UP`` means, so there is no separate consistency field to
    disagree with it.
    """

    timing: FollowUpTiming
    key_source: FollowUpKeySource
    lock: FollowUpLock = FollowUpLock.NONE


def follow_up_read(
    key_source: FollowUpKeySource,
    *,
    timing: FollowUpTiming = FollowUpTiming.AFTER_WRITE,
    lock: FollowUpLock = FollowUpLock.NONE,
) -> FollowUpReadPlan:
    """Create the common single-row follow-up recipe.

    A follow-up read is always defined for one row; a caller that needs it for
    a batch runs it once per row (or folds the keys into an ``IN`` list).
    """
    return FollowUpReadPlan(
        timing=timing,
        key_source=key_source,
        lock=lock,
    )


@dataclass(frozen=True)
class PrimaryKeyShape:
    """The primary key facts a suggestion may condition on.

    ``integer`` and ``database_generated`` are what qualify a key for a
    single-value identity answer such as a session identity function; a string
    key or a caller-supplied key cannot use one.
    """

    columns: Tuple[str, ...]
    integer: bool
    database_generated: bool


@dataclass(frozen=True)
class DMLReturningRequest:
    """The shared question every dialect answers.

    Only facts the ActiveRecord layer can supply uniformly belong here. Version,
    connection and SQL text do not: version lives on the dialect (``self``), the
    connection belongs to the backend, and the suggestion layer never formats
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
    scope: ReturningScope
    follow_up: Optional[FollowUpReadPlan] = None
    batch_keys: BatchKeyLayout = BatchKeyLayout.NONE
    batch_key_step: int = 1
    alternatives: Tuple[DMLReturningFallback, ...] = ()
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
        if (
            self.batch_keys is not BatchKeyLayout.NONE
            and self.scope is not ReturningScope.BATCH_SCALAR
        ):
            raise ValueError("batch key derivation is only meaningful for BATCH_SCALAR")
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
    "ReturningScope",
    "BatchKeyLayout",
    "FollowUpLock",
    "FollowUpTiming",
    "FollowUpKeySource",
    "FollowUpReadPlan",
    "follow_up_read",
    "PrimaryKeyShape",
    "DMLReturningRequest",
    "DMLReturningSuggestion",
]
