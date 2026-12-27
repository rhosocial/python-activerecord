# src/rhosocial/activerecord/backend/dialect/mixins/operator_predicate.py
"""Predicates written with a backend-owned operator symbol.

The node is :class:`~...expression.predicates.operator_predicate.OperatorPredicate`:
it carries an operator that is a **member of a closed enum the backend owns**, so
the set of operators a server adds is enumerable and a bare token can never reach
the artifact.

What this module owns is the mapping: :meth:`OperatorPredicateMixin.operator_symbol`
answers which symbol *this* dialect writes for a member. The default refuses by
name, so a member no dialect has mapped is an error rather than whatever its
value happens to be -- and a dialect that knows the member overrides one method
instead of re-implementing a formatter.

The group declares no master gate: membership is per operator, and the refusal
belongs to the mapping rather than to the dialect as a whole.
"""

from typing import TYPE_CHECKING, Any, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.predicates.operator_predicate import OperatorPredicate


class OperatorPredicateMixin:
    """Operator-symbol mapping and formatter for backend-specific predicates."""

    __capability_gate__ = False

    def operator_symbol(self, operator: Any) -> str:
        """The SQL symbol this dialect writes for *operator*.

        Args:
            operator: The enum member the predicate carries.

        Returns:
            The symbol this dialect writes for that member.

        Raises:
            UnsupportedFeatureError: This dialect maps no symbol for the member.
        """
        from ..exceptions import UnsupportedFeatureError

        member = getattr(operator, "name", None) or repr(operator)
        raise UnsupportedFeatureError(
            self.name,  # type: ignore[attr-defined]
            f"operator {member}",
            "Use an operator this dialect maps, or drop the predicate.",
        )

    def validate_operator_predicate_operands(self, expr: "OperatorPredicate") -> bool:
        """One check: both operands are expressions. Returns True or raises."""
        from ...expression.bases.bases import BaseExpression

        for side in ("left", "right"):
            operand = getattr(expr, side)
            if not isinstance(operand, BaseExpression):
                raise TypeError(
                    f"OperatorPredicate {side} must be a BaseExpression, "
                    f"got {type(operand).__name__}"
                )
        return True

    def format_operator_predicate(self, expr: "OperatorPredicate") -> Tuple[str, tuple]:
        """Format a predicate written with a backend-owned operator.

        Args:
            expr: The predicate node exposing ``operator``, ``left`` and
                ``right``.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: This dialect maps no symbol for the member.
        """
        self.validate_operator_predicate_operands(expr)
        symbol = self.operator_symbol(expr.operator)
        left_sql, left_params = expr.left.to_sql()
        right_sql, right_params = expr.right.to_sql()
        sql = f"{left_sql} {symbol} {right_sql}"
        alias = getattr(expr, "alias", None)
        if alias:
            sql = f"{sql} AS {self.format_identifier(alias)}"  # type: ignore[attr-defined]
        return sql, left_params + right_params


__all__ = ["OperatorPredicateMixin"]
