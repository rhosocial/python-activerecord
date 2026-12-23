# src/rhosocial/activerecord/backend/impl/sqlite/mixins/fts5.py
"""
SQLite FTS5 support mixin.

Provides FTS5 capability detection and SQL formatting.
SQL generation logic is migrated from the FTS5Extension class,
eliminating the singleton delegation layer.
"""

from typing import List, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

from .extension import SQLiteExtensionMixin

if TYPE_CHECKING:
    from ..expression.statements.fts5 import (
        SQLiteFTS5CreateVirtualTable,
        SQLiteFTS5HighlightExpression,
        SQLiteFTS5MatchPredicate,
        SQLiteFTS5RankExpression,
        SQLiteFTS5SnippetExpression,
    )


class SQLiteFTS5Mixin(SQLiteExtensionMixin):
    """Mixin for FTS5 full-text search support.

    Provides version-gated capability detection and SQL formatting
    for FTS5 virtual tables, MATCH predicates, ranking, highlight, and snippet.
    """
    
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_fts5(self) -> bool:
        """Whether FTS5 virtual table is supported.

        Checks compile options first, falls back to version check.
        """
        compile_options = self.get_runtime_param("compile_options", {})
        if compile_options:
            return "ENABLE_FTS5" in compile_options
        return self.version_at_least((3, 9, 0))

    def validate_fts5_gate(self, expr: object) -> bool:
        """One check: FTS5 is available. Returns True or raises."""
        if not self.supports_fts5():
            raise UnsupportedFeatureError(self.name, "FTS5")
        return True

    def supports_fts5_bm25(self) -> bool:
        """Whether BM25 ranking function is supported (available since FTS5 was introduced)."""
        return self.supports_fts5()

    def supports_fts5_highlight(self) -> bool:
        """Whether highlight() function is supported (available since FTS5 was introduced)."""
        return self.supports_fts5()

    def supports_fts5_snippet(self) -> bool:
        """Whether snippet() function is supported (available since FTS5 was introduced)."""
        return self.supports_fts5()

    def get_supported_fts5_tokenizers(self) -> List[str]:
        """Get list of supported FTS5 tokenizers."""
        tokenizers = ["unicode61", "ascii", "porter"]
        if self.supports_fts5() and self.version_at_least((3, 34, 0)):
            tokenizers.append("trigram")
        return tokenizers

    # ========== SQL Formatting ==========

    def format_fts5_match_expression(
        self, expr: "SQLiteFTS5MatchPredicate"
    ) -> Tuple[str, tuple]:
        """Format FTS5 MATCH expression.

        Args:
            expr: SQLiteFTS5MatchPredicate instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_fts5_gate(expr)
        if expr.negate:
            raise ValueError(
                "FTS5 does not support NOT MATCH syntax. Use query-level negation instead (e.g., 'python NOT java')."
            )

        if expr.columns:
            match_query = " OR ".join(f"{c}:{expr.query}" for c in expr.columns)
        else:
            match_query = expr.query

        sql = f"{self.format_identifier(expr.table)} MATCH {self.p()}"
        return sql, (match_query,)

    def format_fts5_create_virtual_table(self, expr: "SQLiteFTS5CreateVirtualTable") -> Tuple[str, tuple]:
        """Format CREATE VIRTUAL TABLE statement for FTS5.

        Args:
            expr: SQLiteFTS5CreateVirtualTable instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_fts5_gate(expr)

        def esc(value: str) -> str:
            return value.replace("'", "''")

        options = []

        if expr.tokenize:
            options.append(f"tokenize='{esc(expr.tokenize)}'")
        elif expr.tokenizer:
            if expr.tokenizer_options:
                opt_parts = [f"{k} {v}" for k, v in expr.tokenizer_options.items()]
                opts_str = " ".join(opt_parts)
                options.append(f"tokenize='{esc(f'{expr.tokenizer} {opts_str}')}'")
            else:
                options.append(f"tokenize='{esc(expr.tokenizer)}'")

        if expr.prefix:
            prefix_str = " ".join(str(p) for p in expr.prefix)
            options.append(f"prefix='{esc(prefix_str)}'")

        if expr.content:
            options.append(f"content='{esc(expr.content)}'")

        if expr.content_rowid:
            options.append(f"content_rowid='{esc(expr.content_rowid)}'")

        cols_str = ", ".join(self.format_identifier(c) for c in expr.columns)

        if options:
            opts_str = ", ".join(options)
            sql = f"CREATE VIRTUAL TABLE {expr.table.to_sql()[0]} USING fts5({cols_str}, {opts_str})"
        else:
            sql = f"CREATE VIRTUAL TABLE {expr.table.to_sql()[0]} USING fts5({cols_str})"

        return sql, ()

    def format_fts5_rank_expression(self, expr: "SQLiteFTS5RankExpression") -> Tuple[str, tuple]:
        """Format FTS5 ranking expression using bm25().

        Args:
            expr: SQLiteFTS5RankExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_fts5_gate(expr)

        def esc(value: str) -> str:
            return value.replace("'", "''")

        if expr.weights and expr.bm25_params:
            weight_str = ", ".join(str(w) for w in expr.weights)
            param_parts = []
            for k, v in expr.bm25_params.items():
                param_parts.extend([f"'{esc(k)}'", str(v)])
            param_str = ", ".join(param_parts)
            sql = f"bm25({expr.table.to_sql()[0]}, {weight_str}, {param_str})"
        elif expr.weights:
            weight_str = ", ".join(str(w) for w in expr.weights)
            sql = f"bm25({expr.table.to_sql()[0]}, {weight_str})"
        elif expr.bm25_params:
            param_parts = []
            for k, v in expr.bm25_params.items():
                param_parts.extend([f"'{esc(k)}'", str(v)])
            param_str = ", ".join(param_parts)
            sql = f"bm25({expr.table.to_sql()[0]}, {param_str})"
        else:
            sql = f"bm25({expr.table.to_sql()[0]})"

        return sql, ()

    def format_fts5_highlight_expression(self, expr: "SQLiteFTS5HighlightExpression") -> Tuple[str, tuple]:
        """Format highlight() function expression.

        Args:
            expr: SQLiteFTS5HighlightExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_fts5_gate(expr)
        sql = (
            f"highlight({expr.table.to_sql()[0]}, "
            f"{self.format_identifier(expr.column)}, {self.p()}, {self.p()})"
        )
        return sql, (expr.prefix_marker, expr.suffix_marker)

    def format_fts5_snippet_expression(self, expr: "SQLiteFTS5SnippetExpression") -> Tuple[str, tuple]:
        """Format snippet() function expression.

        Args:
            expr: SQLiteFTS5SnippetExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """

        self.validate_fts5_gate(expr)
        sql = (
            f"snippet({expr.table.to_sql()[0]}, "
            f"{self.format_identifier(expr.column)}, {self.p()}, {self.p()}, {self.p()}, {self.p()})"
        )
        return sql, (expr.prefix_marker, expr.suffix_marker, expr.ellipsis, expr.context_tokens)
