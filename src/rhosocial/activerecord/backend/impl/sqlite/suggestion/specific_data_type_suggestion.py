# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/specific_data_type_suggestion.py
"""SQLite owns no value types beyond the framework's own list."""

from rhosocial.activerecord.backend.suggestion.definitions import SpecificDataTypeSuggestion

__all__ = ["SQLiteSpecificDataTypeSuggestionMixin"]


class SQLiteSpecificDataTypeSuggestionMixin:
    """The empty half of SQLite's data-type answer."""

    def suggest_specific_data_types(self) -> SpecificDataTypeSuggestion:
        return SpecificDataTypeSuggestion(table={})
