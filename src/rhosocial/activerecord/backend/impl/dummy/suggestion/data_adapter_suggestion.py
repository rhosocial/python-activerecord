# src/rhosocial/activerecord/backend/impl/dummy/suggestion/data_adapter_suggestion.py
"""Dummy's adapter-suggestion answer: the portable baseline, nothing extra."""

from rhosocial.activerecord.backend.suggestion.definitions import DataAdapterSuggestion

__all__ = ["DummyDataAdapterSuggestionMixin"]


class DummyDataAdapterSuggestionMixin:
    """Dummy reuses the portable baseline resolved through its registry."""

    def suggest_data_adapters(self) -> DataAdapterSuggestion:
        """Dummy reuses the portable baseline resolved through its registry."""
        from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
        from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions
        return DataAdapterSuggestion(table=merge_adapter_suggestions({}, PORTABLE_TYPE_MAPPINGS, self.adapter_registry))
