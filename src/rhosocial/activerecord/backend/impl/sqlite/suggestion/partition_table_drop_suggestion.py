# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_table_drop_suggestion.py
"""SQLite's partition table-drop adapter."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import (
    partition_table_drop_answer,
)


class SQLitePartitionTableDropSuggestionMixin:
    """Reuse the independent DROP TABLE answer for the partition operation."""

    def suggest_partition_table_drop(self, request):
        return partition_table_drop_answer(self, request)


__all__ = ["SQLitePartitionTableDropSuggestionMixin"]
