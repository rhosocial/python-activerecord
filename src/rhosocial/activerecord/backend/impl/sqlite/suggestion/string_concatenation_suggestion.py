# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/string_concatenation_suggestion.py
"""SQLite's concatenation answer: the ``||`` operator, no function."""

from typing import Optional

from rhosocial.activerecord.backend.suggestion.definitions.string_concatenation import (
    StringConcatenationRequest,
    StringConcatenationSuggestion,
    concatenation_answer,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_STRING_CONCATENATION_REQUEST = StringConcatenationRequest()

class SQLiteStringConcatenationSuggestionMixin:
    """Answer with the standard SQL operator."""

    #: SQLite concatenates with ``||``, not a named function; a
    #: dialect-specific subclass may still declare one here.
    STRING_CONCATENATION: Optional[str] = None

    def suggest_string_concatenation(
        self, request: StringConcatenationRequest = _DEFAULT_STRING_CONCATENATION_REQUEST
    ) -> StringConcatenationSuggestion:
        return concatenation_answer(
            self.STRING_CONCATENATION, request, type(self).__name__
        )


__all__ = ["SQLiteStringConcatenationSuggestionMixin"]
