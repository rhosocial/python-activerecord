# src/rhosocial/activerecord/backend/impl/dummy/suggestion/index_suggestion.py
"""Dummy dialect's index suggestions."""

from rhosocial.activerecord.backend.suggestion.definitions import IndexTypeSuggestion
from rhosocial.activerecord.backend.suggestion.protocols import IndexTypeSuggestionSupport


class DummyIndexSuggestionMixin(IndexTypeSuggestionSupport):
    def suggest_index_types(self) -> IndexTypeSuggestion:
        return IndexTypeSuggestion(types=("BTREE",))
