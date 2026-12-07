# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/create_table_suggestion.py
"""SQLite's inline CREATE TABLE suggestion."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import create_table_answer


class SQLiteCreateTableSuggestionMixin:
    """SQLite absorbs the declaration into one transactional DDL statement."""

    def suggest_create_table(self, request):
        return create_table_answer(self, request)


__all__ = ["SQLiteCreateTableSuggestionMixin"]
