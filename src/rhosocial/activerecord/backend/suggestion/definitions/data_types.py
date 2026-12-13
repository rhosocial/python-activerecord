# src/rhosocial/activerecord/backend/suggestion/definitions/data_types.py
"""Value definitions for the DDL data-type suggestion methods."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.types._base import DataType


@dataclass(frozen=True)
class DataTypeSuggestion:
    """The storage declaration suggested for each framework-modelled Python type."""

    table: Dict[type, Optional["DataType"]]
    published: bool = True

    def verdict(self, item: type) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one type."""
        if not self.published:
            return "unpublished"
        if item not in self.table or self.table[item] is None:
            return "unlisted"
        return "listed"


@dataclass(frozen=True)
class SpecificDataTypeSuggestion:
    """Storage declarations for this backend's own value classes."""

    table: Dict[type, "DataType"]
    published: bool = True

    def verdict(self, item: type) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one type."""
        if not self.published:
            return "unpublished"
        return "listed" if item in self.table else "unlisted"


@dataclass(frozen=True)
class SubstituteTypeSuggestion:
    """Concept-name -> class this backend stores when it cannot render the concept."""

    mapping: Dict[str, type]
    published: bool = True

    def verdict(self, item: str) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one concept."""
        if not self.published:
            return "unpublished"
        return "listed" if item in self.mapping else "unlisted"


__all__ = [
    "DataTypeSuggestion",
    "SpecificDataTypeSuggestion",
    "SubstituteTypeSuggestion",
]
