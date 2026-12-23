# .../mixins/qualify_clause_mixin.py
"""Per-feature mixin for QualifyClauseSupport. Members/order/signature mirror the protocol."""

from typing import TYPE_CHECKING, Tuple

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.query_parts.query_parts import QualifyClause

class QualifyClauseMixin:
    __capability_group__ = "qualify_clause"
    __capability_gate__ = True

    def supports_qualify_clause(self) -> bool:
            """Whether QUALIFY clause is supported.

            Defaults to False; dialects that support it override this.
            """
            return False

    def validate_qualify_clause_gate(self, expr: "QualifyClause") -> bool:
        """One check: the QUALIFY clause is supported. Returns True or raises."""
        if not self.supports_qualify_clause():
            raise UnsupportedFeatureError(self.name, "QUALIFY expr")
        return True

    def format_qualify_clause(self, expr: "QualifyClause") -> Tuple[str, tuple]:
            """Format a QUALIFY expr.

            Args:
                expr: QualifyClause exposing a ``condition`` expression.

            Returns:
                Tuple of (SQL string, parameters tuple).

            Raises:
                UnsupportedFeatureError: If QUALIFY clauses are unsupported.
            """
            self.validate_qualify_clause_gate(expr)

            condition_sql, condition_params = expr.condition.to_sql()
            return f"QUALIFY {condition_sql}", condition_params
