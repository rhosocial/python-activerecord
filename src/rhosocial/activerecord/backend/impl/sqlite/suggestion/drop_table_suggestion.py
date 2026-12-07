# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/drop_table_suggestion.py
"""SQLite's inline DROP TABLE suggestion."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import drop_table_answer


class SQLiteDropTableSuggestionMixin:
    """SQLite renders DROP TABLE inline inside the surrounding transaction."""

    def suggest_drop_table(self, request):
        return drop_table_answer(self, request)


__all__ = ["SQLiteDropTableSuggestionMixin"]
