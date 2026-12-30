# src/rhosocial/activerecord/backend/dialect/mixins/collation.py
"""Dialect mixin for expression-level COLLATE support."""
from typing import Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.collation import CollateFunction


class CollationMixin:
    """Mixin adding support for expression-level ``COLLATE`` clauses.

    Provides a hook for validating collation names and formatting the
    ``<expr> COLLATE <collation>`` form.
    """

    #: No group-level master gate: ``format_collation_name`` is a spelling hook
    #: that dialects override independently of whether COLLATE itself exists,
    #: so the domain's capability is answered at the expression entry
    #: (``validate_collate_expression``) rather than by one group switch.
    __capability_gate__ = False

    def supports_collate_expression(self) -> bool:
        """Whether expression-level COLLATE is supported.

        Defaults to False.
        """
        return False

    def validate_collate_expression(self, expr: "CollateFunction") -> bool:
        """One check: expression-level COLLATE is supported."""
        if not self.supports_collate_expression():
            raise UnsupportedFeatureError(self.name, "COLLATE expression")
        return True

    def validate_collation_name(self, expr: "CollateFunction") -> bool:
        """One check: the collation name is acceptable.

        The core default accepts; a stricter dialect overrides this and raises.
        Spelling is a separate contract (:meth:`format_collation_name`).
        """
        return True

    def format_collation_name(self, expr: "CollateFunction") -> str:
        """Spell the validated collation name.

        The core default uses the name as written; a dialect with a different
        spelling (quoting, folding, prefix) overrides this method.
        """
        raise UnsupportedFeatureError(self.name, "COLLATE collation validation")

    def format_collate_expression(self, expr: "CollateFunction") -> Tuple[str, tuple]:
        """Format expression-level COLLATE (plus outer alias).

        Args:
            expr: CollateFunction object to format.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expression.

        Raises:
            UnsupportedFeatureError: If the dialect does not support COLLATE
                expressions, or if the collation name is invalid.
        """
        self.validate_collate_expression(expr)
        self.validate_collation_name(expr)
        expression_sql, params = expr.expression.to_sql()
        collation_sql = self.format_collation_name(expr)
        sql = f"{expression_sql} COLLATE {collation_sql}"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, params
