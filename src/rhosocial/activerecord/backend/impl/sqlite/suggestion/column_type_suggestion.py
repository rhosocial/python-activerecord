# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/column_type_suggestion.py
"""SQLite's answer to "which column class does this annotation mean here".

The Python-type -> column-class table itself is data and stays in
``rhosocial.activerecord.backend.impl.sqlite.mixins.column_type``; it is read
lazily inside the method so this module never imports the mixin package at
import time (that would close a cycle through ``sqlite.mixins``).

The empty half of the answer lives in :mod:`.specific_column_type_suggestion`;
this mixin inherits it so the pair stays one cohesive advice.
"""
from rhosocial.activerecord.backend.suggestion.definitions import ColumnTypeSuggestion

from .specific_column_type_suggestion import SQLiteSpecificColumnTypeSuggestionMixin

__all__ = ["SQLiteColumnTypeSuggestionMixin"]


class SQLiteColumnTypeSuggestionMixin(SQLiteSpecificColumnTypeSuggestionMixin):
    """SQLite's answer to "which column class does this annotation mean here"."""

    def suggest_column_types(self) -> ColumnTypeSuggestion:
        from ..mixins.column_type import SQLITE_COLUMN_TYPES

        return ColumnTypeSuggestion(table=dict(SQLITE_COLUMN_TYPES))
