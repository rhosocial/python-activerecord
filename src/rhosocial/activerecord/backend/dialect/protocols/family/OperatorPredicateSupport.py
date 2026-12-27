# src/rhosocial/activerecord/backend/dialect/protocols/family/OperatorPredicateSupport.py
"""Protocol mirror of OperatorPredicateMixin (family-level feature group). Members/order/signatures identical."""

from typing import Any, Tuple, TYPE_CHECKING
from typing import runtime_checkable, Protocol

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.predicates.operator_predicate import OperatorPredicate


@runtime_checkable
class OperatorPredicateSupport(Protocol):
    def operator_symbol(self, operator: Any) -> str:
        ...  # pragma: no cover

    def validate_operator_predicate_operands(self, expr: "OperatorPredicate") -> bool:
        ...  # pragma: no cover

    def format_operator_predicate(self, expr: "OperatorPredicate") -> Tuple[str, tuple]:
        ...  # pragma: no cover
