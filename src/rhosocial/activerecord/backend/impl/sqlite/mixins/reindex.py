# src/rhosocial/activerecord/backend/impl/sqlite/mixins/reindex.py
"""
SQLite-specific Reindex implementation.

This module provides the SQLiteReindexMixin class.
"""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:
    from ..expression.statements.reindex import SQLiteReindexStatement


class SQLiteReindexMixin:
    """Mixin for SQLite REINDEX statement support.

    Implements the SQLiteReindexSupport protocol, providing methods for
    REINDEX capability detection and SQL formatting.
    """
    
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_reindex(self) -> bool:
        """SQLite supports REINDEX statement."""
        return True

    def supports_reindex_expressions(self) -> bool:
        """SQLite 3.53.0+ supports REINDEX EXPRESSIONS."""
        return self.version_at_least((3, 53, 0))

    def validate_reindex_gate(self, expr: object) -> bool:
        """One check: REINDEX is available. Returns True or raises."""
        if not self.supports_reindex():
            raise UnsupportedFeatureError(self.name, "REINDEX")
        return True

    def format_reindex_statement(self, expr: "SQLiteReindexStatement") -> Tuple[str, tuple]:
        """Format REINDEX statement for SQLite.

        SQLite REINDEX syntax:
        - REINDEX                          -- Rebuild all indexes
        - REINDEX table_name               -- Rebuild all indexes on table
        - REINDEX index_name               -- Rebuild specific index
        - REINDEX EXPRESSIONS              -- Rebuild all expression indexes (3.53.0+)

        Args:
            expr: SQLiteReindexStatement object

        Returns:
            Tuple of (SQL string, empty parameters tuple)

        Raises:
            UnsupportedFeatureError: If REINDEX EXPRESSIONS is requested on
                SQLite versions below 3.53.0.
        """

        self.validate_reindex_gate(expr)
        if expr.expressions:
            if not self.supports_reindex_expressions():
                raise UnsupportedFeatureError(
                    self.name, "REINDEX EXPRESSIONS", "REINDEX EXPRESSIONS requires SQLite 3.53.0 or later."
                )
            return "REINDEX EXPRESSIONS", ()

        if expr.index:
            return f"REINDEX {expr.index.to_sql()[0]}", ()

        if expr.table:
            return f"REINDEX {expr.table.to_sql()[0]}", ()

        return "REINDEX", ()

