# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_table_drop_suggestion.py
"""Dummy's partition table-drop adapter."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import (
    partition_table_drop_answer,
)


class DummyPartitionTableDropSuggestionMixin:
    """Reuse the independent DROP TABLE answer for the partition operation."""

    def suggest_partition_table_drop(self, request):
        return partition_table_drop_answer(self, request)


__all__ = ["DummyPartitionTableDropSuggestionMixin"]
