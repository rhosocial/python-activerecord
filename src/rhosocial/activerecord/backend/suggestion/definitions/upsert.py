# src/rhosocial/activerecord/backend/suggestion/definitions/upsert.py
"""Value definitions for the upsert suggestion.

The suggestion answers what an INSERT does when a row with the same unique
key already exists: which mechanism the dialect can use, and whether it can
honour the caller's intent at all. It is a policy value, not a formatting
instruction: the caller creates the clause from it.

The request carries only facts -- which action, whether a target was named,
which columns take the proposed value, whether a WHERE guard was asked for,
the object kind and whether this is a batch. The predicate itself never
crosses this boundary; the suggestion needs to know that a guard exists, not
what it says. Version stays on the dialect and never travels in the request.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .dml_returning import ObjectKind
from .state import SuggestionAnswerStatus


class ConflictAction(str, Enum):
    """What the caller wants on a conflict."""

    __str__ = str.__str__

    DO_NOTHING = "do_nothing"
    DO_UPDATE = "do_update"


class UpsertMechanism(str, Enum):
    """The clause form a dialect uses for an INSERT conflict, by kind.

    ``CONFLICT_CLAUSE`` is PostgreSQL/SQLite's ``ON CONFLICT``;
    ``DUPLICATE_KEY_CLAUSE`` is MySQL/MariaDB's ``ON DUPLICATE KEY``. The
    spelling is the formatter's business, not this value's.
    """

    __str__ = str.__str__

    CONFLICT_CLAUSE = "conflict_clause"
    DUPLICATE_KEY_CLAUSE = "duplicate_key_clause"


class UpsertTargetMode(str, Enum):
    """Whether the clause names the uniqueness that triggers it.

    ``IMPLICIT`` means the clause fires on any unique violation and the
    caller did not name one. A dialect that cannot name a target must refuse
    a request that does; it may never answer ``IMPLICIT`` for one.
    """

    __str__ = str.__str__

    EXPLICIT = "explicit"
    IMPLICIT = "implicit"


class UpsertFallback(str, Enum):
    """Routes a refusal can point at, by kind (the words live in ``reason``)."""

    __str__ = str.__str__

    #: A different statement form expresses the intent (MERGE, UPDATE OR INSERT).
    OTHER_STATEMENT = "other_statement"
    #: A newer server version offers the clause.
    NEWER_VERSION = "newer_version"
    #: Read the row, then write it, in the same transaction.
    SELECT_THEN_WRITE = "select_then_write"
    #: The write targets an object that is not writable.
    WRITABLE_OBJECT = "writable_object"


@dataclass(frozen=True)
class UpsertRequest:
    """The shared question every dialect answers.

    Only facts the ActiveRecord layer can supply uniformly belong here.
    ``target`` and ``update_columns`` are database **column names**: the model
    maps its field names before asking, so a backend never learns a Python
    field name. ``constraint`` names a unique constraint instead of columns;
    ``target_guarded`` says the target names a partial index's predicate.
    """

    action: ConflictAction
    target: Tuple[str, ...] = ()
    update_columns: Tuple[str, ...] = ()
    guarded_update: bool = False
    target_guarded: bool = False
    constraint: Optional[str] = None
    object_kind: ObjectKind = ObjectKind.TABLE
    bulk: bool = False

    def __post_init__(self) -> None:
        """Reject a request that is internally inconsistent or typed loosely."""
        if not isinstance(self.action, ConflictAction):
            raise TypeError(f"action must be a ConflictAction, got {type(self.action).__name__}")
        for name in ("target", "update_columns"):
            value = getattr(self, name)
            if isinstance(value, str):
                raise TypeError(f"{name} must be a sequence of column names, not a bare string")
            value = tuple(value)
            for item in value:
                if not isinstance(item, str):
                    raise TypeError(f"{name} entries must be strings")
                if not item:
                    raise ValueError(f"{name} entries must not be empty")
            if len(value) != len(set(value)):
                raise ValueError(f"{name} contains a duplicate column name")
            object.__setattr__(self, name, value)

        if self.constraint is not None:
            if not isinstance(self.constraint, str) or not self.constraint:
                raise TypeError("constraint must be a non-empty name")
            if self.target:
                raise ValueError("a constraint and a column target are alternatives")

        if self.target_guarded and not self.target:
            raise ValueError("a target predicate needs a conflict target column list")

        if self.action is ConflictAction.DO_NOTHING:
            if self.update_columns:
                raise ValueError("DO_NOTHING cannot write columns back")
            if self.guarded_update:
                raise ValueError("DO_NOTHING cannot carry an update guard")
        else:
            if not self.update_columns:
                raise ValueError("DO_UPDATE needs at least one column")


@dataclass(frozen=True)
class UpsertSuggestion:
    """The one plan a dialect returns for the upsert question."""

    status: SuggestionAnswerStatus
    mechanism: Optional[UpsertMechanism] = None
    target_mode: Optional[UpsertTargetMode] = None
    alternatives: Tuple[UpsertFallback, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        """A satisfied answer names a mechanism; a refusal names a reason."""
        if self.status is SuggestionAnswerStatus.SATISFIED:
            if self.mechanism is None:
                raise ValueError("a satisfied answer must name a mechanism")
            if self.target_mode is None:
                raise ValueError("a satisfied answer must state the target mode")
            if (
                self.mechanism is UpsertMechanism.DUPLICATE_KEY_CLAUSE
                and self.target_mode is not UpsertTargetMode.IMPLICIT
            ):
                raise ValueError(
                    "a duplicate-key clause fires on any unique violation; " "it cannot be EXPLICIT"
                )
        else:
            if self.mechanism is not None or self.target_mode is not None:
                raise ValueError("a refusal carries no mechanism or target mode")
            if not self.reason:
                raise ValueError("a refusal must state a reason")


__all__ = [
    "ConflictAction",
    "UpsertMechanism",
    "UpsertTargetMode",
    "UpsertFallback",
    "UpsertRequest",
    "UpsertSuggestion",
]
