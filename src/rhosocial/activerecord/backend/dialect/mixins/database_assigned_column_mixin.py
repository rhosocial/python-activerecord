# src/rhosocial/activerecord/backend/dialect/mixins/database_assigned_column_mixin.py
"""Mixin for DatabaseAssignedColumnSupport. Members/order/signature mirror the protocol."""


class DatabaseAssignedColumnMixin:
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "database_assigned_integer_column"
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True

    def supports_database_assigned_integer_column(self) -> bool:
        return False  # default: no database-assigned integer column

    def validate_database_assigned_integer_column_gate(self, expr: object) -> bool:
        """One check: the engine assigns the integer primary key."""
        from ...exceptions import UnsupportedFeatureError

        if not self.supports_database_assigned_integer_column():
            raise UnsupportedFeatureError(self.name, "database-assigned integer column")
        return True
