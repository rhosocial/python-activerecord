# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_maintenance_suggestion.py
"""SQLite's partition-maintenance answer.

SQLite has no table partitioning, so every operation is refused explicitly
instead of returning silence. The refusal names a fallback -- separate tables
for a build, DML for a table drop, a manual migration otherwise -- so the
caller is told what to do instead of guessing.
"""

from typing import TYPE_CHECKING

from ....suggestion import partition_refusal
from ....suggestion.definitions import PartitionFallback, PartitionOperation

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import (
        PartitionMaintenanceSuggestion,
        PartitionRequest,
    )


class SQLitePartitionMaintenanceSuggestionMixin:
    """Refuse every partition-maintenance operation with a fallback."""

    def suggest_partition_maintenance(
        self, request: "PartitionRequest"
    ) -> "PartitionMaintenanceSuggestion":
        reason = "SQLite has no table partitioning"
        return partition_refusal(request, reason, self._partition_alternatives(request.operation))

    @staticmethod
    def _partition_alternatives(operation: PartitionOperation) -> tuple:
        if operation is PartitionOperation.BUILD:
            return (
                PartitionFallback.WRITE_SEPARATE_TABLES,
                PartitionFallback.MANUAL_MIGRATION,
            )
        if operation is PartitionOperation.TABLE_DROP:
            return (PartitionFallback.DML, PartitionFallback.MANUAL_MIGRATION)
        return (PartitionFallback.MANUAL_MIGRATION,)


__all__ = ["SQLitePartitionMaintenanceSuggestionMixin"]
