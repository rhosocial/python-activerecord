# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/specific_data_adapter_suggestion.py
"""SQLite owns no adapter types beyond the portable baseline."""

from rhosocial.activerecord.backend.suggestion.definitions import SpecificDataAdapterSuggestion

__all__ = ["SQLiteSpecificDataAdapterSuggestionMixin"]


class SQLiteSpecificDataAdapterSuggestionMixin:
    """The empty half of SQLite's adapter answer."""

    def suggest_specific_data_adapters(self) -> SpecificDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return SpecificDataAdapterSuggestion(table={})
