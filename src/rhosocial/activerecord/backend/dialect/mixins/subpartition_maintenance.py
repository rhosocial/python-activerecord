# src/rhosocial/activerecord/backend/dialect/mixins/subpartition_maintenance.py
"""Generic subpartition-maintenance capability switches.

The existing ``supports_subpartitioning`` declaration switch answers whether
subpartitioning exists at all. These members answer the seven maintenance
intents independently and default to unsupported. As with parent maintenance,
each switch states whether the engine has the *direct* statement; an equivalent
workaround belongs to the suggestion layer.
"""

from __future__ import annotations


class SubpartitionMaintenanceMixin:
    """Default-negative capability surface for subpartition maintenance."""

    __capability_gate__ = False

    def supports_add_subpartition(self) -> bool:
        """Whether the engine has a direct ADD SUBPARTITION statement."""
        return False

    def supports_drop_subpartition(self) -> bool:
        """Whether the engine has a direct DROP SUBPARTITION statement."""
        return False

    def supports_split_subpartition(self) -> bool:
        """Whether the engine has a direct SPLIT SUBPARTITION statement."""
        return False

    def supports_merge_subpartition(self) -> bool:
        """Whether the engine has a direct MERGE SUBPARTITION statement."""
        return False

    def supports_move_subpartition(self) -> bool:
        """Whether the engine has a direct MOVE SUBPARTITION statement."""
        return False

    def supports_exchange_subpartition(self) -> bool:
        """Whether the engine has a direct EXCHANGE SUBPARTITION statement."""
        return False

    def supports_coalesce_subpartition(self) -> bool:
        """Whether the engine has a direct COALESCE SUBPARTITION statement."""
        return False


__all__ = ["SubpartitionMaintenanceMixin"]
