# src/rhosocial/activerecord/backend/suggestion/protocols/text_encoding_suggestion.py
"""TextEncodingSuggestionSupport -- the charset and collation a backend recommends."""

from typing import Protocol, runtime_checkable

from ..definitions.table_options import TextEncodingRequest, TextEncodingSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_TEXT_ENCODING_REQUEST = TextEncodingRequest()

@runtime_checkable
class TextEncodingSuggestionSupport(Protocol):
    """A dialect's preferred character set and collation."""

    def suggest_text_encoding(
        self, request: TextEncodingRequest = _DEFAULT_TEXT_ENCODING_REQUEST
    ) -> TextEncodingSuggestion:
        """Return the charset/collation this dialect recommends, or a refusal."""
        ...  # pragma: no cover
