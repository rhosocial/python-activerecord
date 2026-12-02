# src/rhosocial/activerecord/backend/dialect/protocols/query/RepeatSupport.py
"""Protocol mirroring RepeatMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.advanced_functions import RepeatFunction


@runtime_checkable
class RepeatSupport(Protocol):
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "string_ops"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def format_repeat_expression(self, expr: "RepeatFunction") -> Tuple[str, tuple]:
        ...  # pragma: no cover
