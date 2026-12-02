# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/data_type_suggestions.py
"""SQLite's **suggested data types**: the declaration a bare field gets here.

This is the DDL half of SQLite's type answer, and it is deliberately separate
from :mod:`.column_type`: that table says which *operations* a value has here,
this one says what a column's declaration is when a field writes only a Python
type.

SQLite has no ``VARCHAR(n)`` that behaves differently from ``TEXT``, no
``DECIMAL`` of fixed precision, and no spatial or vector type at all. So the
suggestions are the affinities SQLite really stores, not a pretence of the
SQL-standard family:

* text and everything the adapters render as text (``UUID``, geometry,
  bit strings, ranges, MAC addresses) -> ``TEXT``;
* documents and containers (``dict``/``list``/``tuple``/``set``/``frozenset``,
  and ``Vector``, whose adapter writes JSON) -> ``JSON``, which SQLite stores
  as ``TEXT`` with JSON1 operations;
* binary -> ``BLOB``;
* numbers, booleans, temporal values -> ``INTEGER``/``REAL``/``NUMERIC``, as
  the formatters render them.

Every call returns a **fresh dict** whose values are this module's read-only
templates. A ``DataType``'s dialect is a mutable rendering attribute, so a
caller binds the dialect on a **copy of the one entry it uses** -- the table
itself is never rebound. Copying the whole table per call was measured at
~100 us (``copy.copy`` costs more than constructing a fresh instance), and the
derivation path copies the single entry anyway.
"""
from rhosocial.activerecord.backend.suggestion.definitions import DataTypeSuggestion, ExtraDataTypeSuggestion, SubstituteTypeSuggestion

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


class SQLiteDataTypeSuggestionsMixin:
    """SQLite's answer to "what declaration does a bare field get here"."""

    def suggest_data_types(self) -> DataTypeSuggestion:
        return DataTypeSuggestion(table=dict(SQLITE_DATA_TYPE_SUGGESTIONS))



    def suggest_substitute_types(self) -> SubstituteTypeSuggestion:
        """Cross-backend type-consistency suggestions for SQLite.

        Values are the suggested replacement DataType **classes** (same
        value type as :meth:`supports_data_types`). Suggestions reflect
        SQLite's real storage model:

        - ``uuid`` / ``enum`` / ``xml``: no native types, so ``uuid`` and ``enum``
          degrade to TEXT affinity, and SQLite stores an XML document as text
          with no validation, so all three are suggested as ``SQLiteTextType``.
        - ``binary`` / ``varbinary``: no fixed/variable-length byte-string
          types, so everything is BLOB affinity (the same mapping
          ``parse_type`` applies to ``BINARY`` / ``VARBINARY`` type
          strings), and the suggested replacement is ``SQLiteBlobType``.
        - ``array``: SQLite has no array type. An array column is stored as
          text (or as a JSON document in it), so ``SQLiteTextType`` is what
          this backend actually stores.

        Types the type mixin does render (``json``, ``jsonb``, ``varchar``,
        ``date``, ...) are deliberately absent: they already have a rendering
        path here, so there is nothing to suggest (suggested keys and
        supported keys are disjoint by contract).
        """
        from ..expression.types.types import SQLiteBlobType, SQLiteTextType

        return SubstituteTypeSuggestion(mapping={
            "uuid": SQLiteTextType,
            "enum": SQLiteTextType,
            "xml": SQLiteTextType,
            "array": SQLiteTextType,
            "binary": SQLiteBlobType,
            "varbinary": SQLiteBlobType,
        })

    def suggest_extra_data_types(self) -> ExtraDataTypeSuggestion:
        return ExtraDataTypeSuggestion(table={})


__all__ = ["SQLITE_DATA_TYPE_SUGGESTIONS", "SQLiteDataTypeSuggestionsMixin"]
