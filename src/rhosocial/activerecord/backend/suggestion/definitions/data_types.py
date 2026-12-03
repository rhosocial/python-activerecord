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


@dataclass(frozen=True)
class SpecificDataTypeSuggestion:
    """Storage declarations for this backend's own value classes."""

    table: Dict[type, "DataType"]


@dataclass(frozen=True)
class SubstituteTypeSuggestion:
    """Concept-name -> class this backend stores when it cannot render the concept."""

    mapping: Dict[str, type]


__all__ = [
    "DataTypeSuggestion",
    "SpecificDataTypeSuggestion",
    "SubstituteTypeSuggestion",
]
