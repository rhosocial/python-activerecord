# .../mixins/column_attribute_mixin.py
"""Mixin for ColumnAttributeSupport. Members/order/signature mirror the protocol."""
from ...expression.bases.bases import BaseExpression

from typing import Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements.ddl_table import ColumnClause

class ColumnAttributeMixin:
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def format_column_attribute(self, expr: "ColumnClause") -> "Tuple[str, tuple]":
            """Render one expression-layer column clause as a definition fragment.

            The subject is a :class:`BaseExpression` node: :class:`CollationClause`,
            :class:`CharacterSetClause`, :class:`IdentityClause` or
            :class:`AutoIncrementClause`. Each names its own formatter through
            ``format_method``, so this method only has to dispatch.

            AR-layer ``ColumnAttribute`` objects are translated by the deriver
            (``base.derivation._translated_column_attributes``) before they reach
            ``ColumnDefinition.attributes``; render-time translation no longer
            exists.
            """
            from ..exceptions import UnsupportedFeatureError
            from ...expression.statements.ddl_table import (
                CharacterSetClause,
                CollationClause,
            )

            if not isinstance(expr, BaseExpression):
                raise UnsupportedFeatureError(
                    self.name,
                    f"COLUMN CLAUSE {type(expr).__name__}",
                    f"{self.name} cannot render this column clause; declare it "
                    f"only on backends that support it.",
                )
            if isinstance(expr, CollationClause):
                if not self.supports_column_collation():
                    raise UnsupportedFeatureError(self.name, "column-level COLLATE")
                return self.format_collation_clause(expr)
            if isinstance(expr, CharacterSetClause):
                if not self.supports_column_character_set():
                    raise UnsupportedFeatureError(self.name, "column-level CHARACTER SET")
                return self.format_character_set_clause(expr)
            formatter = getattr(self, expr.format_method, None)
            if formatter is None:
                raise UnsupportedFeatureError(
                    self.name,
                    f"{type(expr).__name__} formatter",
                    f"{self.name} has no formatter for the column clause "
                    f"{type(expr).__name__}; declare it only on backends that "
                    f"support it.",
                )
            return formatter(expr)
