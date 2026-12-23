# src/rhosocial/activerecord/backend/dialect/protocols/ddl/partition_maintenance.py
"""Generic capability contract for parent-partition maintenance."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class PartitionMaintenanceSupport(Protocol):
    """Support switches for operations on an existing partitioned table."""

    def supports_add_partition(self) -> bool: ...  # pragma: no cover

    def supports_drop_partition(self) -> bool: ...  # pragma: no cover

    def supports_truncate_partition(self) -> bool: ...  # pragma: no cover

    def supports_detach_partition(self) -> bool: ...  # pragma: no cover

    def supports_attach_partition(self) -> bool: ...  # pragma: no cover

    def supports_exchange_partition(self) -> bool: ...  # pragma: no cover

    def supports_exchange_partition_with_validation(self) -> bool: ...  # pragma: no cover

    def supports_exchange_partition_without_validation(self) -> bool: ...  # pragma: no cover

    def supports_split_partition(self) -> bool: ...  # pragma: no cover

    def supports_merge_partition(self) -> bool: ...  # pragma: no cover

    def supports_coalesce_partition(self) -> bool: ...  # pragma: no cover

    def supports_remove_partitioning(self) -> bool: ...  # pragma: no cover

    def supports_move_partition(self) -> bool: ...  # pragma: no cover

    def supports_analyze_partition(self) -> bool: ...  # pragma: no cover

    def supports_check_partition(self) -> bool: ...  # pragma: no cover

    def supports_optimize_partition(self) -> bool: ...  # pragma: no cover

    def supports_rebuild_partition(self) -> bool: ...  # pragma: no cover

    def supports_repair_partition(self) -> bool: ...  # pragma: no cover


__all__ = ["PartitionMaintenanceSupport"]
