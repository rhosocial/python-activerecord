# src/rhosocial/activerecord/backend/dialect/protocols/query/RepeatSupport.py
"""Protocol mirroring RepeatMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.advanced_functions import RepeatFunction


@runtime_checkable
class RepeatSupport(Protocol):
    def format_repeat_expression(self, expr: "RepeatFunction") -> Tuple[str, tuple]:
        ...  # pragma: no cover
