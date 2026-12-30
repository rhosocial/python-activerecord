# src/rhosocial/activerecord/backend/expression/predicates/operator_predicate.py
"""A predicate stated by a backend operator: ``left <op> right``.

Some operators exist only in one engine and exist only as *predicates*: PGroonga
adds ``tsvector &@~ query`` (query-language search), ``column &@ keyword``,
``column &=~ query`` and their array forms. Those are not scalar expressions --
the comparison's value is a boolean the WHERE clause consumes -- yet the only
node that could carry them, :class:`~...expression.operators.operators.BinaryExpression`,
is a *value* expression. A WHERE clause accepts a value expression only by
runtime tolerance, so the type system said one thing and the tree did another.

This node states the missing predicate. Two rules make it safe:

* the operator is a **member of a closed enum the backend owns**
  (``PgRoongaOperator.QUERY_MATCH``), never a bare token. A bare string could be
  any text at all, and the artifact would then carry engine syntax with nothing
  to validate it against; the enum keeps the set of operators enumerable, and
  the dialect maps each member to the symbol it writes
  (:meth:`~...dialect.mixins.predicate.OperatorPredicateSupport.operator_symbol`).
  A member no dialect maps is refused at format time by name;
* both operands are **expressions**. A bare value is refused instead of being
  turned into a bind parameter here, because the formatter does not decide what
  the caller meant.

The node is an :class:`~...expression.bases.bases.SQLPredicate`, so it composes
with ``AND`` / ``OR`` / ``NOT`` and belongs in a WHERE clause by type.
"""

from enum import Enum
from typing import TYPE_CHECKING, Any

from ..bases.bases import BaseExpression, SQLPredicate

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class OperatorPredicate(SQLPredicate):
    """One predicate written with a backend-owned operator.

    Example:
        >>> OperatorPredicate(
        ...     dialect, PgRoongaOperator.QUERY_MATCH, Column(dialect, "body"), Parameter(dialect, "x")
        ... ).to_sql()
        ('"body" &@~ ?', ('x',))
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_operator_predicate"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        operator: Any,
        left: BaseExpression,
        right: BaseExpression,
    ) -> None:
        super().__init__(dialect)
        if not isinstance(operator, Enum):
            raise TypeError(
                "OperatorPredicate operator must be a member of a backend operator "
                f"enum, got {type(operator).__name__}: {operator!r}"
            )
        if not isinstance(left, BaseExpression):
            raise TypeError(
                f"OperatorPredicate left must be a BaseExpression, got {type(left).__name__}"
            )
        if not isinstance(right, BaseExpression):
            raise TypeError(
                f"OperatorPredicate right must be a BaseExpression, got {type(right).__name__}"
            )
        self.operator = operator
        self.left = left
        self.right = right


__all__ = ["OperatorPredicate"]
