# src/rhosocial/activerecord/backend/suggestion/protocols/explain_format_suggestion.py
"""ExplainFormatSuggestionSupport -- the EXPLAIN format a backend recommends."""

from typing import Protocol, runtime_checkable

from ..definitions import ExplainFormatRequest, ExplainFormatSuggestion

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_REQUEST = ExplainFormatRequest()


@runtime_checkable
class ExplainFormatSuggestionSupport(Protocol):
    """A dialect's answer to one EXPLAIN-format question.

    The request is a frozen facts-only value with a default, so a zero-argument
    call keeps working during the migration window; a caller with facts passes
    one request object instead of a loose keyword bundle.
    """

    def suggest_explain_format(
        self, request: ExplainFormatRequest = _DEFAULT_REQUEST
    ) -> ExplainFormatSuggestion:
        """Return the EXPLAIN format this dialect recommends for ``request``."""
        ...  # pragma: no cover
