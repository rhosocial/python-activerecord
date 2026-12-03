# src/rhosocial/activerecord/backend/impl/dummy/suggestion/extra_data_adapter_suggestion.py
"""The dummy owns no adapter types beyond the portable baseline."""

from rhosocial.activerecord.backend.suggestion.definitions import ExtraDataAdapterSuggestion

__all__ = ["DummyExtraDataAdapterSuggestionMixin"]


class DummyExtraDataAdapterSuggestionMixin:
    """The empty half of the dummy's adapter answer."""

    def suggest_extra_data_adapters(self) -> ExtraDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return ExtraDataAdapterSuggestion(table={})
