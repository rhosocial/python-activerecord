# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/extra_data_adapter_suggestion.py
"""SQLite owns no adapter types beyond the portable baseline."""

from rhosocial.activerecord.backend.suggestion.definitions import ExtraDataAdapterSuggestion

__all__ = ["SQLiteExtraDataAdapterSuggestionMixin"]


class SQLiteExtraDataAdapterSuggestionMixin:
    """The empty half of SQLite's adapter answer."""

    def suggest_extra_data_adapters(self) -> ExtraDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return ExtraDataAdapterSuggestion(table={})
