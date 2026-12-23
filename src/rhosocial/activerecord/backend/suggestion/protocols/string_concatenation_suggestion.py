# src/rhosocial/activerecord/backend/suggestion/protocols/string_concatenation_suggestion.py
"""StringConcatenationSuggestionSupport -- concatenation form suggestion.

The method is named for the operation, not for one spelling of it: a dialect
may answer with the ``||`` operator or with a named function.
"""

from typing import Protocol, runtime_checkable

from ..definitions.string_concatenation import (
    StringConcatenationRequest,
    StringConcatenationSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_STRING_CONCATENATION_REQUEST = StringConcatenationRequest()

@runtime_checkable
class StringConcatenationSuggestionSupport(Protocol):
    """Answers how this dialect concatenates text, for a caller's preference."""

    def suggest_string_concatenation(
        self, request: StringConcatenationRequest = _DEFAULT_STRING_CONCATENATION_REQUEST
    ) -> StringConcatenationSuggestion:
        """Answer with a mechanism and (for a function) its name, or refuse."""
        ...  # pragma: no cover
