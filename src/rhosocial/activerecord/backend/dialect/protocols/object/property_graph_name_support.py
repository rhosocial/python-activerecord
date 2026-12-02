# src/rhosocial/activerecord/backend/dialect/protocols/object/PropertyGraphNameSupport.py
"""Protocol mirroring PropertyGraphNameMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.objects.graph import PropertyGraph


@runtime_checkable
class PropertyGraphNameSupport(Protocol):
    def format_property_graph_object(self, expr: "PropertyGraph") -> Tuple[str, tuple]:
        ...  # pragma: no cover
