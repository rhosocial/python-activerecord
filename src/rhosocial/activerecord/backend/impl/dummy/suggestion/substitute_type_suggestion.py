# src/rhosocial/activerecord/backend/impl/dummy/suggestion/substitute_type_suggestion.py
"""The dummy dialect substitutes nothing: it renders the portable surface."""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    SubstituteTypeRequest,
    SubstituteTypeSuggestion,
    substitute_type_answer,
)

__all__ = ["DummySubstituteTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SUBSTITUTE_TYPE_REQUEST = SubstituteTypeRequest()

class DummySubstituteTypeSuggestionMixin:
    """The empty half of the dummy's type-substitution answer."""

    def suggest_substitute_types(
        self, request: SubstituteTypeRequest = _DEFAULT_SUBSTITUTE_TYPE_REQUEST
    ) -> SubstituteTypeSuggestion:
        """No substitution: the dummy renders the portable SQL surface."""
        return substitute_type_answer({}, request)
