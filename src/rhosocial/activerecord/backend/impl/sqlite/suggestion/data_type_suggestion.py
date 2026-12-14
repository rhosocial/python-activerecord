# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/data_type_suggestion.py
"""SQLite's **suggested data types**: the declaration a bare field gets here.

This is the DDL half of SQLite's type answer, and it is deliberately separate
from :mod:`.column_type_suggestion`: that table says which *operations* a value
has here, this one says what a column's declaration is when a field writes
only a Python type.

The table itself is data and stays in the plural compatibility module
(``data_type_suggestions``); it is read lazily inside the method so this
module never imports that module at import time.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    DataTypeEntry,
    DataTypeRequest,
    DataTypeSuggestion,
    data_type_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)

__all__ = ["SQLiteDataTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_TYPE_REQUEST = DataTypeRequest()

class SQLiteDataTypeSuggestionMixin:
    """SQLite's answer to "what declaration does a bare field get here"."""

    def suggest_data_types(
        self, request: DataTypeRequest = _DEFAULT_DATA_TYPE_REQUEST
    ) -> DataTypeSuggestion:
        from .data_type_suggestions import SQLITE_DATA_TYPE_SUGGESTIONS

        entries = {
            python_type: DataTypeEntry.valued(data_type)
            for python_type, data_type in SQLITE_DATA_TYPE_SUGGESTIONS.items()
            if data_type is not None
        }
        reports = type_property_reports(request.requested, request.requested)
        return data_type_answer(entries, request, DataTypeSuggestion, reports)
