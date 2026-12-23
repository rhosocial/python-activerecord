# src/rhosocial/activerecord/backend/dialect/mixins/partition_maintenance.py
"""Generic parent-partition maintenance capability switches.

Each switch states one backend fact: whether the engine has the *direct*
statement named by the method. A backend that can reach the same intent through
another verb answers ``False`` here and expresses the workaround in the
suggestion layer, which answers from the user's point of view. The conservative
default is unsupported, so a dialect opts in only for statements its real SQL
grammar supports.
"""

from __future__ import annotations


class PartitionMaintenanceMixin:
    """Default-negative capability surface for parent-partition maintenance."""

    __capability_gate__ = False

    def supports_add_partition(self) -> bool:
        """Whether the engine has a direct ADD PARTITION statement."""
        return False

    def supports_drop_partition(self) -> bool:
        """Whether the engine has a direct DROP PARTITION statement."""
        return False

    def supports_truncate_partition(self) -> bool:
        """Whether the engine has a direct TRUNCATE PARTITION statement."""
        return False

    def supports_detach_partition(self) -> bool:
        """Whether the engine has a direct DETACH PARTITION statement."""
        return False

    def supports_attach_partition(self) -> bool:
        """Whether the engine has a direct ATTACH PARTITION statement."""
        return False

    def supports_exchange_partition(self) -> bool:
        """Whether the engine has a direct EXCHANGE PARTITION statement."""
        return False

    def supports_exchange_partition_with_validation(self) -> bool:
        """Whether EXCHANGE PARTITION has a direct WITH VALIDATION spelling."""
        return False

    def supports_exchange_partition_without_validation(self) -> bool:
        """Whether EXCHANGE PARTITION has a direct WITHOUT VALIDATION spelling."""
        return False

    def supports_split_partition(self) -> bool:
        """Whether the engine has a direct SPLIT PARTITION statement."""
        return False

    def supports_merge_partition(self) -> bool:
        """Whether the engine has a direct MERGE PARTITION(S) statement."""
        return False

    def supports_coalesce_partition(self) -> bool:
        """Whether the engine has a direct COALESCE PARTITION statement."""
        return False

    def supports_remove_partitioning(self) -> bool:
        """Whether the engine has a direct REMOVE PARTITIONING statement."""
        return False

    def supports_move_partition(self) -> bool:
        """Whether the engine has a direct MOVE PARTITION statement."""
        return False

    def supports_analyze_partition(self) -> bool:
        """Whether the engine has a direct per-partition ANALYZE statement."""
        return False

    def supports_check_partition(self) -> bool:
        """Whether the engine has a direct per-partition CHECK statement."""
        return False

    def supports_optimize_partition(self) -> bool:
        """Whether the engine has a direct per-partition OPTIMIZE statement."""
        return False

    def supports_rebuild_partition(self) -> bool:
        """Whether the engine has a direct per-partition REBUILD statement."""
        return False

    def supports_repair_partition(self) -> bool:
        """Whether the engine has a direct per-partition REPAIR statement."""
        return False


__all__ = ["PartitionMaintenanceMixin"]
