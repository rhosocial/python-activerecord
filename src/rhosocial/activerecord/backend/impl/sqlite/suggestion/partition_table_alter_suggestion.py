# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_table_alter_suggestion.py
"""SQLite's partition table alter suggestion.

SQLite has no table partitioning, so there is no mechanism to suggest for any
strategy. The answer is the explicit "unsupported" state (``False``), not
silence: the caller can report it as unavailable rather than guessing.
Unconditional, consults no probe.
"""

from typing import TYPE_CHECKING

from ....suggestion.definitions import partition_property_reports
from ....suggestion import PartitionTableAlterSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import PartitionRequest


class SQLitePartitionTableAlterSuggestionMixin:
    """Answer SQLite's lack of partition partition table alter explicitly."""

    def suggest_partition_table_alter(
        self, request: "PartitionRequest"
    ) -> PartitionTableAlterSuggestion:
        reason = "SQLite has no table partitioning"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionTableAlterSuggestion(False, reason=reason, property_reports=reports)
