# src/rhosocial/activerecord/backend/impl/dummy/suggestion/specific_data_type_suggestion.py
"""The dummy owns no value types beyond the framework's own list."""

from rhosocial.activerecord.backend.suggestion.definitions import SpecificDataTypeSuggestion

__all__ = ["DummySpecificDataTypeSuggestionMixin"]


class DummySpecificDataTypeSuggestionMixin:
    """The empty half of the dummy's data-type answer."""

    def suggest_specific_data_types(self) -> SpecificDataTypeSuggestion:
        return SpecificDataTypeSuggestion(table={})
