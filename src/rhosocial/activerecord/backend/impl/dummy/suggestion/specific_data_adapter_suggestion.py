# src/rhosocial/activerecord/backend/impl/dummy/suggestion/specific_data_adapter_suggestion.py
"""The dummy owns no adapter types beyond the portable baseline."""

from rhosocial.activerecord.backend.suggestion.definitions import SpecificDataAdapterSuggestion

__all__ = ["DummySpecificDataAdapterSuggestionMixin"]


class DummySpecificDataAdapterSuggestionMixin:
    """The empty half of the dummy's adapter answer."""

    def suggest_specific_data_adapters(self) -> SpecificDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return SpecificDataAdapterSuggestion(table={})
