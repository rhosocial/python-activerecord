# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/index_suggestion.py
"""SQLite's index suggestions."""

from rhosocial.activerecord.backend.suggestion.definitions import IndexTypeSuggestion
from rhosocial.activerecord.backend.suggestion.protocols import IndexTypeSuggestionSupport


class SQLiteIndexSuggestionMixin(IndexTypeSuggestionSupport):
    def suggest_index_types(self) -> IndexTypeSuggestion:
        return IndexTypeSuggestion(types=("BTREE",))
