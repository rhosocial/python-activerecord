# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_maintenance_suggestion.py
"""Dummy's partition-maintenance answer: the portable baseline, declined.

The dummy models no partitioned storage, so every operation is refused
explicitly rather than answered with silence. It implements the protocol so
the portable baseline can be exercised end to end; concrete backends override
it with their own chains and refusals.
"""

from typing import TYPE_CHECKING

from ....suggestion import partition_refusal
from ....suggestion.definitions import PartitionFallback, PartitionOperation

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion.definitions import (
        PartitionMaintenanceSuggestion,
        PartitionRequest,
    )


class DummyPartitionMaintenanceSuggestionMixin:
    """Refuse every partition-maintenance operation with a fallback."""

    def suggest_partition_maintenance(
        self, request: "PartitionRequest"
    ) -> "PartitionMaintenanceSuggestion":
        reason = "the dummy models no partitioned storage"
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


__all__ = ["DummyPartitionMaintenanceSuggestionMixin"]
