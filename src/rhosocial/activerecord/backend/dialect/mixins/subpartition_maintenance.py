# src/rhosocial/activerecord/backend/dialect/mixins/subpartition_maintenance.py
"""Generic subpartition-maintenance capability switches.

The existing ``supports_subpartitioning`` declaration switch answers whether
subpartitioning exists at all. These members answer the seven maintenance
intents independently and default to unsupported.
"""

from __future__ import annotations


class SubpartitionMaintenanceMixin:
    """Default-negative capability surface for subpartition maintenance."""

    __capability_gate__ = False

    def supports_add_subpartition(self) -> bool:
        return False

    def supports_drop_subpartition(self) -> bool:
        return False

    def supports_split_subpartition(self) -> bool:
        return False

    def supports_merge_subpartition(self) -> bool:
        return False

    def supports_move_subpartition(self) -> bool:
        return False

    def supports_exchange_subpartition(self) -> bool:
        return False

    def supports_coalesce_subpartition(self) -> bool:
        return False


__all__ = ["SubpartitionMaintenanceMixin"]
