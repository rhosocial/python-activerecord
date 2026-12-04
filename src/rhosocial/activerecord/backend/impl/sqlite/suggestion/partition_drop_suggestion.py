# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_drop_suggestion.py
"""SQLite's partition drop suggestion.

SQLite has no table partitioning, so there is no mechanism to suggest for any
strategy. The answer is the explicit "unsupported" state (``False``), not silence:
the caller can report it as unavailable rather than guessing. Unconditional,
consults no probe.
"""

from typing import TYPE_CHECKING

from ....suggestion.definitions import partition_property_reports
from ....suggestion import PartitionDropSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import PartitionRequest


class SQLitePartitionDropSuggestionMixin:
    """Answer SQLite's lack of partition partition drop explicitly."""

    def suggest_partition_drop(self, request: "PartitionRequest") -> PartitionDropSuggestion:
        reason = "SQLite has no table partitioning"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionDropSuggestion(False, reason=reason, property_reports=reports)
