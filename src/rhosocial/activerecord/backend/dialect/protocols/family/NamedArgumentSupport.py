# src/rhosocial/activerecord/backend/dialect/protocols/family/NamedArgumentSupport.py
"""Protocol mirror of NamedArgumentMixin (family-level feature group). Members/order/signatures identical."""

from typing import Optional, Tuple, TYPE_CHECKING
from typing import runtime_checkable, Protocol

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.named_argument import NamedArgument


@runtime_checkable
class NamedArgumentSupport(Protocol):
    def supports_named_arguments(self) -> bool:
        ...  # pragma: no cover

    def named_argument_operator(self) -> Optional[str]:
        ...  # pragma: no cover

    def validate_named_arguments_gate(self, expr: "NamedArgument") -> bool:
        ...  # pragma: no cover

    def format_named_argument(self, expr: "NamedArgument") -> Tuple[str, tuple]:
        ...  # pragma: no cover
