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
from typing import Optional, Tuple


class ObjectKind(str, Enum):
    """The object an INSERT targets; a view is not assumed writable."""

    TABLE = "table"
    VIEW = "view"


class ReturningMechanism(str, Enum):
    """How the new record or identity comes back."""

    RETURNING = "returning"
    OUTPUT = "output"
    RETURNING_INTO = "returning_into"
    LAST_INSERT_ID = "last_insert_id"
    FOLLOW_UP = "follow_up"
    NONE = "none"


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


class ReturningConsistency(str, Enum):
    """The consistency a follow-up read needs.

    ``SAME_TRANSACTION`` is the strong form: the insert and the read must share
    one explicit transaction. ``SAME_SESSION`` means the same connection is
    enough for the engine to see its own write. ``NONE`` means the engine gives
    no transaction guarantee and the read is best effort.
    """

    SAME_TRANSACTION = "same_transaction"
    SAME_SESSION = "same_session"
    NONE = "none"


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


__all__ = [
    "ObjectKind",
    "ReturningMechanism",
    "ReturningResult",
    "ReturningColumns",
    "ReturningValueType",
    "ReturningScope",
    "ReturningConsistency",
    "PrimaryKeyShape",
    "DMLReturningRequest",
    "DMLReturningSuggestion",
]
