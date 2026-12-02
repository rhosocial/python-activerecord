# src/rhosocial/activerecord/backend/dialect/protocols/query/TrimSupport.py
"""Protocol mirroring TrimMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.advanced_functions import TrimExpression


@runtime_checkable
class TrimSupport(Protocol):
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def format_trim_expression(self, expr: "TrimExpression") -> Tuple[str, Tuple]:
        ...  # pragma: no cover
