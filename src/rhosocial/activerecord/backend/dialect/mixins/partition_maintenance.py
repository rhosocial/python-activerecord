# src/rhosocial/activerecord/backend/dialect/mixins/partition_maintenance.py
"""Generic parent-partition maintenance capability switches.

Each switch states one backend fact. Suggestion methods compose these facts to
answer how an operation should be carried out; they are not part of this mixin.
The conservative default is unsupported, so a dialect opts in only for operations
its real SQL grammar and runtime behaviour support.
"""

from __future__ import annotations


class PartitionMaintenanceMixin:
    """Default-negative capability surface for parent-partition maintenance."""

    __capability_gate__ = False

    def supports_add_partition(self) -> bool:
        return False

    def supports_drop_partition(self) -> bool:
        return False

    def supports_truncate_partition(self) -> bool:
        return False

    def supports_detach_partition(self) -> bool:
        return False

    def supports_attach_partition(self) -> bool:
        return False

    def supports_exchange_partition(self) -> bool:
        return False

    def supports_exchange_partition_with_validation(self) -> bool:
        return False

    def supports_exchange_partition_without_validation(self) -> bool:
        return False

    def supports_split_partition(self) -> bool:
        return False

    def supports_merge_partition(self) -> bool:
        return False

    def supports_coalesce_partition(self) -> bool:
        return False

    def supports_remove_partitioning(self) -> bool:
        return False

    def supports_move_partition(self) -> bool:
        return False

    def supports_analyze_partition(self) -> bool:
        return False

    def supports_check_partition(self) -> bool:
        return False

    def supports_optimize_partition(self) -> bool:
        return False

    def supports_rebuild_partition(self) -> bool:
        return False

    def supports_repair_partition(self) -> bool:
        return False


__all__ = ["PartitionMaintenanceMixin"]
