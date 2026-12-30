# src/rhosocial/activerecord/backend/dialect/mixins/temporal.py
"""Temporal table formatting for the dialect layer.

Provides capability probes and SQL formatting for system-versioned temporal
tables. The QUALIFY clause support has been merged into DQLMixin.
"""
from typing import Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.datetime import TemporalOptionsExpression


class TemporalTableMixin:
    """Mixin for SYSTEM_TIME temporal table support."""

    #: The group is named for the capability its single probe answers.
    __capability_group__ = "temporal_tables"
    __capability_gate__ = True

    def supports_temporal_tables(self) -> bool:
        """Whether temporal tables are supported.

        Defaults to False; dialects that support them override this.
        """
        return False

    def validate_temporal_tables_gate(self, expr: "TemporalOptionsExpression") -> bool:
        """One check: temporal table queries are supported."""
        from ..exceptions import UnsupportedFeatureError

        if not self.supports_temporal_tables():
            raise UnsupportedFeatureError(self.name, "temporal tables")
        return True

    def format_temporal_options_expression(self, expr: "TemporalOptionsExpression") -> Tuple[str, tuple]:
        """Format temporal table options.

        Args:
            expr: Temporal options expression exposing an ``options`` mapping.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            ValueError: If no temporal options were provided.
        """
        self.validate_temporal_tables_gate(expr)
        if not expr.options:
            raise ValueError(
                "Temporal options cannot be empty. If no temporal options are needed, "
                "don't call format_temporal_options_expression."
            )
        sql_parts, params = ["FOR SYSTEM_TIME"], []
        # Add temporal options to SQL parts based on the options provided
        for key, value in expr.options.items():
            sql_parts.append(f"{key.upper()} {self.get_parameter_placeholder()}")
            params.append(value)
        return " ".join(sql_parts), tuple(params)
