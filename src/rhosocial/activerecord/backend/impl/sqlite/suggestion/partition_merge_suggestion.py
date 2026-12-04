# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_merge_suggestion.py
"""SQLite's partition merge suggestion.

SQLite has no table partitioning, so there is no mechanism to suggest for any
strategy. The answer is the explicit "unsupported" state (``False``), not
silence: the caller can report it as unavailable rather than guessing.
Unconditional, consults no probe.
"""

from typing import TYPE_CHECKING

from ....suggestion.definitions import partition_property_reports
from ....suggestion import PartitionMergeSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import PartitionRequest


class SQLitePartitionMergeSuggestionMixin:
    """Answer SQLite's lack of partition partition merge explicitly."""

    def suggest_partition_merge(self, request: "PartitionRequest") -> PartitionMergeSuggestion:
        reason = "SQLite has no table partitioning"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionMergeSuggestion(False, reason=reason, property_reports=reports)
