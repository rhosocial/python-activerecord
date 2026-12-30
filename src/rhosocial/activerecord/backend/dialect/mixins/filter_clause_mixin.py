# .../mixins/filter_clause_mixin.py
"""Per-feature mixin for FilterClauseSupport. Members/order/signature mirror the protocol."""

from typing import TYPE_CHECKING, Tuple

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements.filter_clause import FilterClause


class FilterClauseMixin:
    __capability_group__ = "filter_clause"
    __capability_gate__ = True

    def supports_filter_clause(self) -> bool:
        """Whether FILTER clause on aggregate functions is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def validate_filter_clause_gate(self, expr: "FilterClause") -> bool:
        """One check: the FILTER clause is supported. Returns True or raises."""
        if not self.supports_filter_clause():
            raise UnsupportedFeatureError(self.name, "FILTER clause")
        return True

    def format_filter_clause(self, expr: "FilterClause") -> "Tuple[str, tuple]":
        """Format a FILTER clause.

        Args:
            expr: "FilterClause" containing the condition.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted clause.

        Raises:
            UnsupportedFeatureError: If FILTER clauses are unsupported.
        """
        self.validate_filter_clause_gate(expr)

        condition_sql, condition_params = expr.condition.to_sql()
        return f"FILTER (WHERE {condition_sql})", condition_params
