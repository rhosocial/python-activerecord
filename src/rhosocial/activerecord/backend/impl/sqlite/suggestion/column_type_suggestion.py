# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/column_type_suggestion.py
"""SQLite's answer to "which column class does this annotation mean here".

The Python-type -> column-class table itself is data and stays in
``rhosocial.activerecord.backend.impl.sqlite.mixins.column_type``; it is read
lazily inside the method so this module never imports the mixin package at
import time (that would close a cycle through ``sqlite.mixins``).

The empty half of the answer lives in :mod:`.specific_column_type_suggestion`;
this mixin inherits it so the pair stays one cohesive advice.
"""

from rhosocial.activerecord.backend.suggestion.definitions.column_types import (
    ColumnTypeEntry,
    ColumnTypeRequest,
    ColumnTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    TypeFallback,
    type_property_reports,
)

from .specific_column_type_suggestion import SQLiteSpecificColumnTypeSuggestionMixin

__all__ = ["SQLiteColumnTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_TYPE_REQUEST = ColumnTypeRequest()

class SQLiteColumnTypeSuggestionMixin(SQLiteSpecificColumnTypeSuggestionMixin):
    """SQLite's answer to "which column class does this annotation mean here"."""

    def suggest_column_types(
        self, request: ColumnTypeRequest = _DEFAULT_COLUMN_TYPE_REQUEST
    ) -> ColumnTypeSuggestion:
        from ..mixins.column_type import SQLITE_COLUMN_TYPES

        entries = {}
        for python_type, column_class in SQLITE_COLUMN_TYPES.items():
            if column_class is None:
                entries[python_type] = ColumnTypeEntry.refused(
                    (TypeFallback.SUPPLY_DECLARATION, TypeFallback.TEXT_CARRIER),
                    "SQLite has no column class for this annotation; supply one "
                    "with UseColumnType",
                )
            else:
                entries[python_type] = ColumnTypeEntry.valued(column_class)
        reports = type_property_reports(request.requested, request.requested)
        return ColumnTypeSuggestion.from_table(entries, request, reports)
