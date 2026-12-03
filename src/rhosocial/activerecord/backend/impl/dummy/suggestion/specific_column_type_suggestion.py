# src/rhosocial/activerecord/backend/impl/dummy/suggestion/specific_column_type_suggestion.py
"""The dummy owns no column classes beyond the framework's own table."""

from rhosocial.activerecord.backend.suggestion.definitions import SpecificColumnTypeSuggestion

__all__ = ["DummySpecificColumnTypeSuggestionMixin"]


class DummySpecificColumnTypeSuggestionMixin:
    """The empty half of the dummy's column-type answer."""

    def suggest_specific_column_types(self) -> SpecificColumnTypeSuggestion:
        """No backend-owned specific column types."""
        return SpecificColumnTypeSuggestion(table={})
