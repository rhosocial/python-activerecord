# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/column_type_suggestion.py
"""SQLite's answer to "which column class does this annotation mean here".

The Python-type -> column-class table itself is data and stays in
``rhosocial.activerecord.backend.impl.sqlite.mixins.column_type``; it is read
lazily inside the methods so this module never imports the mixin package at
import time (that would close a cycle through ``sqlite.mixins``).
"""
from rhosocial.activerecord.backend.suggestion.definitions import (
    ColumnTypeSuggestion,
    ExtraColumnTypeSuggestion,
)

__all__ = ["SQLiteColumnTypeSuggestionMixin"]


class SQLiteColumnTypeSuggestionMixin:
    """SQLite's answer to "which column class does this annotation mean here"."""

    def suggest_column_types(self) -> ColumnTypeSuggestion:
        from ..mixins.column_type import SQLITE_COLUMN_TYPES

        return ColumnTypeSuggestion(table=dict(SQLITE_COLUMN_TYPES))

    def suggest_extra_column_types(self) -> ExtraColumnTypeSuggestion:
        """No backend-owned extra column types."""
        return ExtraColumnTypeSuggestion(table={})