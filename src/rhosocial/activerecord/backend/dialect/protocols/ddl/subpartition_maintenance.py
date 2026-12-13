# src/rhosocial/activerecord/backend/dialect/protocols/ddl/subpartition_maintenance.py
"""Generic capability contract for subpartition maintenance."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class SubpartitionMaintenanceSupport(Protocol):
    """Support switches for the seven subpartition-maintenance intents."""

    def supports_add_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_drop_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_split_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_merge_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_move_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_exchange_subpartition(self) -> bool: ...  # pragma: no cover

    def supports_coalesce_subpartition(self) -> bool: ...  # pragma: no cover


__all__ = ["SubpartitionMaintenanceSupport"]
