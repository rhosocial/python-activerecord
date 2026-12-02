# src/rhosocial/activerecord/backend/impl/sqlite/mixins/rtree.py
"""
SQLite R-Tree support mixin.

Provides R-Tree capability detection and SQL formatting.
SQL generation logic is migrated from the RTreeExtension class,
eliminating the singleton delegation layer.
"""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

from .extension import SQLiteExtensionMixin

if TYPE_CHECKING:
    from ..expression.statements.rtree import SQLiteRTreeCreateVirtualTable, SQLiteRTreeRangeQuery


class SQLiteRTreeMixin(SQLiteExtensionMixin):
    """Mixin for R-Tree spatial index support.

    Provides version-gated capability detection and SQL formatting
    for R-Tree virtual tables and range queries.
    """
    
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_rtree(self) -> bool:
        """Whether R-Tree virtual table is supported.

        Checks compile options first, falls back to version check.
        """
        compile_options = self.get_runtime_param("compile_options", {})
        if compile_options:
            return "ENABLE_RTREE" in compile_options
        return self.version_at_least((3, 6, 0))

    def validate_rtree_gate(self, expr: object) -> bool:
        """One check: R-Tree is available. Returns True or raises."""
        if not self.supports_rtree():
            raise UnsupportedFeatureError(self.name, "R-Tree")
        return True

    # ========== SQL Formatting ==========

    def format_rtree_create_virtual_table(self, expr: "SQLiteRTreeCreateVirtualTable") -> Tuple[str, tuple]:
        """Format CREATE VIRTUAL TABLE statement for R-Tree.

        Args:
            expr: SQLiteRTreeCreateVirtualTable instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_rtree_gate(expr)
        if self.version < (3, 6, 0):
            raise UnsupportedFeatureError(
                getattr(self, "name", "sqlite"), "R-Tree", "R-Tree requires SQLite 3.6.0 or later."
            )

        id_col = self.format_identifier("id")
        cols = [id_col]
        for i in range(expr.dimensions):
            cols.append(self.format_identifier(f"min{i}"))
            cols.append(self.format_identifier(f"max{i}"))

        table = expr.table.to_sql()[0]
        cols_str = ", ".join(cols)

        parts = []

        if expr.content_rowid and expr.content_table is None:
            self._validate_safe_identifier(expr.content_rowid)

        if expr.content_table is not None:
            self._validate_safe_identifier(expr.content_table.name)
            parts.append(
                f"content='{self.escape_sql_string(expr.content_table.name)}'"
            )
            # R-Tree counts each of content= and content_rowid= as a column
            # of its own, and the total has to stay odd -- so the two go
            # together, and one without the other is a statement SQLite
            # refuses. The rowid name defaults to "rowid", which is what
            # SQLite itself assumes, so naming it changes nothing but the
            # column count.
            rowid = expr.content_rowid or "rowid"
            self._validate_safe_identifier(rowid)
            parts.append(f"content_rowid='{self.escape_sql_string(rowid)}'")

        if parts:
            full = f"{cols_str}, {', '.join(parts)}"
        else:
            full = cols_str

        sql = f"CREATE VIRTUAL TABLE {table} USING rtree({full})"
        return sql, ()

    def format_rtree_range_query(self, expr: "SQLiteRTreeRangeQuery") -> Tuple[str, tuple]:
        """Format range query for R-Tree table.

        Args:
            expr: SQLiteRTreeRangeQuery instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_rtree_gate(expr)
        table = expr.table.to_sql()[0]
        conditions = []
        params = []
        for i, (min_val, max_val) in enumerate(expr.ranges):
            if expr.column_names and i < len(expr.column_names):
                min_col = self.format_identifier(expr.column_names[i][0])
                max_col = self.format_identifier(expr.column_names[i][1])
            else:
                min_col = f"{table}.{self.format_identifier(f'min{i}')}"
                max_col = f"{table}.{self.format_identifier(f'max{i}')}"
            conditions.append(f"{min_col} <= {self.p()} AND {max_col} >= {self.p()}")
            params.extend([max_val, min_val])

        sql = f"SELECT * FROM {table} WHERE {' AND '.join(conditions)}"
        return sql, tuple(params)
