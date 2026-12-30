# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/data_type_suggestions.py
"""SQLite's **suggested data types**: compatibility module for the table.

The answer itself is split by responsibility and lives in three modules:

* :mod:`.data_type_suggestion` -- ``suggest_data_types``;
* :mod:`.specific_data_type_suggestion` -- ``suggest_specific_data_types``;
* :mod:`.substitute_type_suggestion` -- ``suggest_substitute_types``.

This plural module keeps the data table and the aggregate mixin name, so
existing imports and the dialect composition keep working. It declares no
suggestion method of its own: the answer is inherited from the split modules.

SQLite has no ``VARCHAR(n)`` that behaves differently from ``TEXT``, no
``DECIMAL`` of fixed precision, and no spatial or vector type at all. So the
suggestions are the affinities SQLite really stores, not a pretence of the
SQL-standard family:

* text and everything the adapters format as text (``UUID``, geometry,
  bit strings, ranges, MAC addresses) -> ``TEXT``;
* documents and containers (``dict``/``list``/``tuple``/``set``/``frozenset``,
  and ``Vector``, whose adapter writes JSON) -> ``JSON``, which SQLite stores
  as ``TEXT`` with JSON1 operations;
* binary -> ``BLOB``;
* numbers, booleans, temporal values -> ``INTEGER``/``REAL``/``NUMERIC``, as
  the formatters format them.

Every call returns a **fresh dict** whose values are this module's read-only
templates. A ``DataType``'s dialect is a mutable formatting attribute, so a
caller binds the dialect on a **copy of the one entry it uses** -- the table
itself is never rebound. Copying the whole table per call was measured at
~100 us (``copy.copy`` costs more than constructing a fresh instance), and the
derivation path copies the single entry anyway.
"""
import datetime
import decimal
import enum
import uuid
from typing import Any, Dict, Optional

from rhosocial.activerecord.backend.adapters import (
    AwareDatetime,
    BitString,
    Geometry,
    IPAddress,
    MacAddress,
    Multirange,
    Range,
    Vector,
)
from rhosocial.activerecord.backend.expression.types import (
    BlobType,
    BooleanType,
    DateType,
    DecimalType,
    DoubleType,
    IntegerType,
    IntervalType,
    JsonType,
    TextType,
    TimeType,
    TimestampType,
    TimestampTzType,
    VarCharType,
)
from rhosocial.activerecord.backend.impl.sqlite.expression.types import SQLiteTextType

from .data_type_suggestion import SQLiteDataTypeSuggestionMixin
from .specific_data_type_suggestion import SQLiteSpecificDataTypeSuggestionMixin
from .substitute_type_suggestion import SQLiteSubstituteTypeSuggestionMixin

#: SQLite's suggested storage declaration per framework-modelled Python type.
SQLITE_DATA_TYPE_SUGGESTIONS: Dict[Any, Optional[Any]] = {
    bool: BooleanType(),
    int: IntegerType(),
    float: DoubleType(),
    decimal.Decimal: DecimalType(),
    str: TextType(),
    bytes: BlobType(),
    bytearray: BlobType(),
    datetime.date: DateType(),
    datetime.time: TimeType(),
    # An instant: SQLite's formatter spells this TIMESTAMP WITH TIME ZONE even
    # though the affinity is numeric -- the declaration carries the semantics.
    AwareDatetime: TimestampTzType(precision=3),
    # Milliseconds, the framework's timestamp default: SQLite stores the value
    # as NUMERIC either way, so declaring precision costs nothing here and
    # keeps the declaration identical across backends.
    datetime.datetime: TimestampType(precision=3),
    datetime.timedelta: IntervalType(),
    # The generic UUIDType has no formatter on SQLite; the dialect's own text
    # type is the declaration it actually stores.
    uuid.UUID: SQLiteTextType(),
    dict: JsonType(),
    list: JsonType(),
    tuple: JsonType(),
    set: JsonType(),
    frozenset: JsonType(),
    enum.Enum: VarCharType(length=255),
    # Complex families: no native type, carried as text/JSON.
    Geometry: TextType(),
    Vector: JsonType(),
    BitString: TextType(),
    Range: TextType(),
    Multirange: TextType(),
    MacAddress: TextType(),
    IPAddress: TextType(),
}


class SQLiteDataTypeSuggestionsMixin(
    SQLiteDataTypeSuggestionMixin,
    SQLiteSpecificDataTypeSuggestionMixin,
    SQLiteSubstituteTypeSuggestionMixin,
):
    """Compatibility aggregate: the three halves under the old class name."""


__all__ = [
    "SQLITE_DATA_TYPE_SUGGESTIONS",
    "SQLiteDataTypeSuggestionsMixin",
    "SQLiteDataTypeSuggestionMixin",
    "SQLiteSpecificDataTypeSuggestionMixin",
]
