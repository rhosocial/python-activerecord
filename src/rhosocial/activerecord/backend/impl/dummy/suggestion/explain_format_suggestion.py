# src/rhosocial/activerecord/backend/impl/dummy/suggestion/explain_format_suggestion.py
"""Dummy dialect's preferred EXPLAIN format."""

from rhosocial.activerecord.backend.suggestion.definitions import ExplainFormatSuggestion
from rhosocial.activerecord.backend.suggestion.protocols import ExplainFormatSuggestionSupport


class DummyExplainFormatSuggestionMixin(ExplainFormatSuggestionSupport):
    def suggest_explain_format(self) -> ExplainFormatSuggestion:
        return ExplainFormatSuggestion(format="JSON")
