# src/rhosocial/activerecord/backend/dialect/protocols/object/DatabaseNameSupport.py
"""Protocol mirroring DatabaseNameMixin (pure-format/object-naming feature group)."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.objects.namespace import Database


@runtime_checkable
class DatabaseNameSupport(Protocol):
    def format_database_object(self, expr: "Database") -> Tuple[str, tuple]:
        ...  # pragma: no cover
