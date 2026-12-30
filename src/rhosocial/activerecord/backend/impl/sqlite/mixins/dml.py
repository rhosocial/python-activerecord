# src/rhosocial/activerecord/backend/impl/sqlite/mixins/dml.py
"""
SQLite-specific Dml implementation.

This module provides the SQLiteDMLMixin class.
"""

from typing import Any, List, Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:
    from ..expression.statements.fts5 import SQLiteFTS5MatchPredicate
    from rhosocial.activerecord.backend.expression.statements import InsertStatement, ReturningClause

class SQLiteDMLMixin:
    """SQLite-specific INSERT and RETURNING formatting."""
    
    #: This module aggregates statement kinds; it answers no single question.
    __capability_kind__ = "container"


    def format_insert_statement(self, expr: "InsertStatement") -> Tuple[str, tuple]:
        """Format INSERT statement with SQLite-specific OR REPLACE / OR IGNORE support.

        The mutual-exclusion rules are enforced when the node is created, so the
        format path only spells what the node was given.
        """
        if self.strict_validation:
            expr.validate(strict=True)

        all_params: List[Any] = []
        table_sql, table_params = expr.into.to_sql()
        all_params.extend(table_params)

        columns_sql = ""
        if expr.columns:
            columns_sql = "(" + ", ".join([self.format_identifier(c) for c in expr.columns]) + ")"

        source_sql = ""
        from rhosocial.activerecord.backend.expression.statements import (
            DefaultValuesSource,
            ValuesSource,
            SelectSource,
        )

        if isinstance(expr.source, DefaultValuesSource):
            source_sql = "DEFAULT VALUES"
        elif isinstance(expr.source, ValuesSource):
            # Delegate to the base formatter so the cell-vs-bare-value
            # distinction is decided once, in format_insert_values_source,
            # rather than re-implemented here.
            source_sql, values_params = self.format_insert_values_source(expr.source)
            all_params.extend(values_params)
        elif isinstance(expr.source, SelectSource):
            s_sql, s_params = expr.source.select_query.to_sql()
            source_sql = s_sql
            all_params.extend(s_params)
        else:
            # ``InsertDataSource`` is a closed set of the three shapes above.
            # Anything else would format as an INSERT with no source at all,
            # which parses as a statement that does nothing -- so refuse it
            # instead of emitting it.
            raise TypeError(
                f"Unsupported INSERT source: {type(expr.source).__name__}"
            )

        if expr.or_replace:
            sql = f"INSERT OR REPLACE INTO {table_sql} {columns_sql} {source_sql}".strip()
        elif expr.or_ignore:
            sql = f"INSERT OR IGNORE INTO {table_sql} {columns_sql} {source_sql}".strip()
        else:
            sql = f"INSERT INTO {table_sql} {columns_sql} {source_sql}".strip()

        if expr.on_conflict:
            conflict_sql, conflict_params = self.format_on_conflict_clauses(expr)
            sql += f" {conflict_sql}"
            all_params.extend(conflict_params)

        if expr.returning:
            if not self.supports_returning_insert():
                raise UnsupportedFeatureError(
                    self.name,
                    "RETURNING clause in INSERT",
                    "This SQLite version does not support RETURNING in INSERT statements.",
                )
            returning_sql, returning_params = self.format_insert_returning_clause(
                expr.returning
            )
            sql += f" {returning_sql}"
            all_params.extend(returning_params)

        return sql, tuple(all_params)

    def format_returning_clause(self, expr: "ReturningClause") -> Tuple[str, tuple]:
        """Format RETURNING expr."""
        all_params = []
        expr_parts = []
        for item in expr.expressions:
            expr_sql, expr_params = item.to_sql()
            expr_parts.append(expr_sql)
            all_params.extend(expr_params)

        returning_sql = f"RETURNING {', '.join(expr_parts)}"

        if expr.alias:
            returning_sql += f" AS {self.format_identifier(expr.alias)}"

        return returning_sql, tuple(all_params)

    def format_match_predicate(
        self,
        expr: "SQLiteFTS5MatchPredicate",
    ) -> Tuple[str, tuple]:
        """Format full-text search MATCH predicate for FTS5."""
        return self.format_fts5_match_expression(expr)


# =============================================================================
# SQLiteSetOperationMixin — UNION/INTERSECT/EXCEPT formatting
# =============================================================================

