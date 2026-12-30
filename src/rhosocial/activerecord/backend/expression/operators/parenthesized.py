# src/rhosocial/activerecord/backend/expression/operators/parenthesized.py
"""Explicit grouping of an expression."""

from typing import TYPE_CHECKING

from ..bases.bases import BaseExpression

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class ParenthesizedExpression(BaseExpression):
    """Formats ``(expression)``: grouping stated by the tree, not by text.

    Needed wherever an embedded expression's precedence is not guaranteed by
    its own formatting -- for example a disjunction placed inside a conjunction,
    or a compound operand of the ``::`` cast.
    """

    def __init__(self, dialect: "SQLDialectBase", expression: BaseExpression) -> None:
        super().__init__(dialect)
        self.expression = expression

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_parenthesized_expression"
