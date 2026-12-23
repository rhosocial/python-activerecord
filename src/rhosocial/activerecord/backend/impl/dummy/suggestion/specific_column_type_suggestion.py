# src/rhosocial/activerecord/backend/impl/dummy/suggestion/specific_column_type_suggestion.py
"""The dummy owns no column classes beyond the framework's own table."""

from rhosocial.activerecord.backend.suggestion.definitions.column_types import (
    SpecificColumnTypeRequest,
    SpecificColumnTypeSuggestion,
)

__all__ = ["DummySpecificColumnTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST = SpecificColumnTypeRequest()

class DummySpecificColumnTypeSuggestionMixin:
    """The empty half of the dummy's column-type answer."""

    def suggest_specific_column_types(
        self, request: SpecificColumnTypeRequest = _DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST
    ) -> SpecificColumnTypeSuggestion:
        """No backend-owned specific column types."""
        return SpecificColumnTypeSuggestion.from_table({}, request)
