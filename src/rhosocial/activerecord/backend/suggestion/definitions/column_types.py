# src/rhosocial/activerecord/backend/suggestion/definitions/column_types.py
"""Value definitions for the column-type suggestion methods."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Type, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.column_types.column_types import ColumnBase


@dataclass(frozen=True)
class ColumnTypeSuggestion:
    """The column class suggested for each framework-modelled Python type."""

    table: Dict[Any, Optional[Type["ColumnBase"]]]
    published: bool = True

    def verdict(self, item: Any) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one type."""
        if not self.published:
            return "unpublished"
        if item not in self.table or self.table[item] is None:
            return "unlisted"
        return "listed"


@dataclass(frozen=True)
class SpecificColumnTypeSuggestion:
    """Column classes for this backend's own value types."""

    table: Dict[Any, Type["ColumnBase"]]
    published: bool = True

    def verdict(self, item: Any) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one type."""
        if not self.published:
            return "unpublished"
        return "listed" if item in self.table else "unlisted"


__all__ = ["ColumnTypeSuggestion", "SpecificColumnTypeSuggestion"]
