# src/rhosocial/activerecord/backend/dialect/mixins/transactional_d_d_l_mixin.py
"""Mixin for TransactionalDDLSupport. Members/order/signature mirror the protocol."""


class TransactionalDDLMixin:
    
    #: The group is addressed by the capability the probe names, not by the module spelling.
    __capability_group__ = "transactional_ddl"
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True

    def supports_transactional_ddl(self) -> bool:
        return False  # default: DDL not transactional

    def validate_transactional_ddl_gate(self, expr: object) -> bool:
        """One check: the engine's DDL participates in a transaction."""
        from ...exceptions import UnsupportedFeatureError

        if not self.supports_transactional_ddl():
            raise UnsupportedFeatureError(self.name, "transactional DDL")
        return True
