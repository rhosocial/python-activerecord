# src/rhosocial/activerecord/backend/impl/dummy/suggestion/string_concatenation_suggestion.py
"""Dummy's concatenation answer: the ``||`` operator, no function."""

from typing import Optional

from rhosocial.activerecord.backend.suggestion.definitions.string_concatenation import (
    StringConcatenationRequest,
    StringConcatenationSuggestion,
    concatenation_answer,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_STRING_CONCATENATION_REQUEST = StringConcatenationRequest()

class DummyStringConcatenationSuggestionMixin:
    """Answer with the standard SQL operator."""

    #: The function name, when the dialect has one; ``None`` means ``||``.
    STRING_CONCATENATION: Optional[str] = None

    def suggest_string_concatenation(
        self, request: StringConcatenationRequest = _DEFAULT_STRING_CONCATENATION_REQUEST
    ) -> StringConcatenationSuggestion:
        return concatenation_answer(
            self.STRING_CONCATENATION, request, type(self).__name__
        )


__all__ = ["DummyStringConcatenationSuggestionMixin"]
