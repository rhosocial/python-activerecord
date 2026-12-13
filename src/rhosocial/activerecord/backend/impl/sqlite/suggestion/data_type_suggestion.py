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
from rhosocial.activerecord.backend.suggestion.definitions import DataTypeSuggestion

__all__ = ["SQLiteDataTypeSuggestionMixin"]


class SQLiteDataTypeSuggestionMixin:
    """SQLite's answer to "what declaration does a bare field get here"."""

    def suggest_data_types(self) -> DataTypeSuggestion:
        from .data_type_suggestions import SQLITE_DATA_TYPE_SUGGESTIONS

        return DataTypeSuggestion(table=dict(SQLITE_DATA_TYPE_SUGGESTIONS))
