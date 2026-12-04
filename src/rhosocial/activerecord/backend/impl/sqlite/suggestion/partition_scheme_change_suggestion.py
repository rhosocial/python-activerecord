# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_scheme_change_suggestion.py
"""SQLite's partition scheme-change suggestion.

SQLite has no table partitioning, so a change between two partition
declarations has no DDL statement to suggest. The answer is the explicit
"unsupported" state (``False``), not a missing protocol: ``plan_schema_change``
can report it as unavailable instead of falling back to ``missing-protocol``.
Unconditional, consults no probe.
"""

from dataclasses import replace

from ....suggestion import PartitionSchemeChangeSuggestion


class SQLitePartitionSchemeChangeSuggestionMixin:
    """Answer SQLite's lack of partition DDL explicitly."""

    def suggest_partition_scheme_change(
        self, point: PartitionSchemeChangeSuggestion
    ) -> PartitionSchemeChangeSuggestion:
        """Return ``point`` with ``operations=False`` (explicitly unsupported)."""
        return replace(point, operations=False)


__all__ = ["SQLitePartitionSchemeChangeSuggestionMixin"]
