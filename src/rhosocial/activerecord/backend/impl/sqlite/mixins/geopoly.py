# src/rhosocial/activerecord/backend/impl/sqlite/mixins/geopoly.py
"""
SQLite Geopoly support mixin.

Provides Geopoly capability detection and SQL formatting.
SQL generation logic is migrated from the GeopolyExtension class,
eliminating the singleton delegation layer.
"""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

from .extension import SQLiteExtensionMixin

if TYPE_CHECKING:
    from ..expression.statements.geopoly import (
        SQLiteGeopolyAreaExpression,
        SQLiteGeopolyContainsExpression,
        SQLiteGeopolyCreateVirtualTable,
    )


class SQLiteGeopolyMixin(SQLiteExtensionMixin):
    """Mixin for Geopoly polygon geometry support.

    Provides version-gated capability detection and SQL formatting
    for Geopoly virtual tables, point-in-polygon queries, and area calculations.
    """
    
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_geopoly(self) -> bool:
        """Whether Geopoly virtual table is supported.

        Checks compile options first, falls back to version check.
        """
        compile_options = self.get_runtime_param("compile_options", {})
        if compile_options:
            return "ENABLE_GEOPOLY" in compile_options
        return self.version_at_least((3, 26, 0))

    def validate_geopoly_gate(self, expr: object) -> bool:
        """One check: Geopoly is available. Returns True or raises."""
        if not self.supports_geopoly():
            raise UnsupportedFeatureError(self.name, "Geopoly")
        return True

    # ========== SQL Formatting ==========

    def format_geopoly_create_virtual_table(self, expr: "SQLiteGeopolyCreateVirtualTable") -> Tuple[str, tuple]:
        """Format CREATE VIRTUAL TABLE statement for Geopoly.

        Args:
            expr: SQLiteGeopolyCreateVirtualTable instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_geopoly_gate(expr)
        if self.version < (3, 26, 0):
            raise UnsupportedFeatureError(
                getattr(self, "name", "sqlite"), "Geopoly", "Geopoly requires SQLite 3.26.0 or later."
            )

        table = expr.table.to_sql()[0]
        cols = ", ".join(self.format_identifier(c) for c in expr.extra_columns)
        if not cols:
            sql = f"CREATE VIRTUAL TABLE {table} USING geopoly()"
        else:
            sql = f"CREATE VIRTUAL TABLE {table} USING geopoly({cols})"
        return sql, ()

    def format_geopoly_contains_expression(self, expr: "SQLiteGeopolyContainsExpression") -> Tuple[str, tuple]:
        """Format point-in-polygon query.

        Args:
            expr: SQLiteGeopolyContainsExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_geopoly_gate(expr)
        table = expr.table.to_sql()[0]
        sql = f"SELECT * FROM {table} WHERE geopoly_contains_point(_shape, {self.p()}, {self.p()})"
        return sql, (expr.longitude, expr.latitude)

    def format_geopoly_area_expression(self, expr: "SQLiteGeopolyAreaExpression") -> Tuple[str, tuple]:
        """Format area calculation query.

        Args:
            expr: SQLiteGeopolyAreaExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_geopoly_gate(expr)
        table = expr.table.to_sql()[0]
        sql = f"SELECT *, geopoly_area(_shape) as area FROM {table}"
        return sql, ()
