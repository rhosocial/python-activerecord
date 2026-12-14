# src/rhosocial/activerecord/backend/impl/dummy/suggestion/specific_data_type_suggestion.py
"""The dummy owns no value types beyond the framework's own list."""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    SpecificDataTypeRequest,
    SpecificDataTypeSuggestion,
    data_type_answer,
)

__all__ = ["DummySpecificDataTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SPECIFIC_DATA_TYPE_REQUEST = SpecificDataTypeRequest()

class DummySpecificDataTypeSuggestionMixin:
    """The empty half of the dummy's data-type answer."""

    def suggest_specific_data_types(
        self, request: SpecificDataTypeRequest = _DEFAULT_SPECIFIC_DATA_TYPE_REQUEST
    ) -> SpecificDataTypeSuggestion:
        return data_type_answer({}, request, SpecificDataTypeSuggestion)
