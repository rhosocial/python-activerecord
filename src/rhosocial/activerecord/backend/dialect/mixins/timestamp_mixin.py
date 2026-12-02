# src/rhosocial/activerecord/backend/dialect/mixins/timestamp_mixin.py
"""Mixin for TimestampSupport. Members/order/signature mirror the protocol."""


class TimestampMixin:
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "microsecond_timestamp"
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True

    def supports_microsecond_timestamp(self) -> bool:
        return False  # default: no microsecond precision guarantee

    def validate_microsecond_timestamp_gate(self, expr: object) -> bool:
        """One check: the engine keeps microsecond precision."""
        from ...exceptions import UnsupportedFeatureError

        if not self.supports_microsecond_timestamp():
            raise UnsupportedFeatureError(self.name, "microsecond timestamp")
        return True
