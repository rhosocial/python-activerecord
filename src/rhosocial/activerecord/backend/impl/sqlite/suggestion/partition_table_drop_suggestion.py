# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_table_drop_suggestion.py
"""SQLite's partition table drop suggestion.

SQLite has no table partitioning, so there is no mechanism to suggest for any
strategy. The answer is the explicit "unsupported" state (``False``), not
silence: the caller can report it as unavailable rather than guessing.
Unconditional, consults no probe.
"""

from typing import TYPE_CHECKING

from ....suggestion.definitions import partition_property_reports
from ....suggestion import PartitionTableDropSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import PartitionRequest


class SQLitePartitionTableDropSuggestionMixin:
    """Answer SQLite's lack of partition partition table drop explicitly."""

    def suggest_partition_table_drop(
        self, request: "PartitionRequest"
    ) -> PartitionTableDropSuggestion:
        reason = "SQLite has no table partitioning"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionTableDropSuggestion(False, reason=reason, property_reports=reports)
