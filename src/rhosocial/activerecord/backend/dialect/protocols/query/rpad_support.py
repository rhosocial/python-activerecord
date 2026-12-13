# src/rhosocial/activerecord/backend/dialect/protocols/query/RpadSupport.py
"""Protocol mirroring RpadMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.advanced_functions import RpadFunction


@runtime_checkable
class RpadSupport(Protocol):
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "string_ops"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def format_rpad_expression(self, expr: "RpadFunction") -> Tuple[str, tuple]:
        ...  # pragma: no cover
