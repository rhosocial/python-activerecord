# src/rhosocial/activerecord/backend/declaration.py
"""Column declaration vocabulary, living on the Backend side of the boundary.

These are the dialect-free facts a model declares about one column and the
bridge that carries backend-specific column state from a declaration onto an
expression-layer :class:`ColumnDefinition`. The ActiveRecord deriver reads
them one-way; concrete backends extend them (``MySQLColumnOptions`` and
friends) without the Backend layer ever naming an ActiveRecord concept.
"""

from dataclasses import dataclass
from typing import ClassVar, Optional, Type

from .expression.statements import ColumnDefinition


class ColumnAttribute:
    """Base class for dialect-free column attribute declarations."""

    kind: ClassVar[str] = "attribute"


@dataclass(frozen=True)
class IdentityAttribute(ColumnAttribute):
    """Identity-column declaration."""

    kind: ClassVar[str] = "identity"

    generation: str = "BY DEFAULT"
    start: Optional[int] = None
    increment: Optional[int] = None
    minvalue: Optional[int] = None
    maxvalue: Optional[int] = None
    cycle: Optional[bool] = None

    def __post_init__(self) -> None:
        normalized = self.generation.upper()
        if normalized not in ("ALWAYS", "BY DEFAULT"):
            raise ValueError(
                f"identity generation must be 'ALWAYS' or 'BY DEFAULT', got {self.generation!r}"
            )


@dataclass(frozen=True)
class CollationAttribute(ColumnAttribute):
    """Column-level collation declaration."""

    kind: ClassVar[str] = "collation"

    name: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("collation attribute requires a non-empty name")


@dataclass(frozen=True)
class CharacterSetAttribute(ColumnAttribute):
    """Column-level character-set declaration."""

    kind: ClassVar[str] = "character_set"

    name: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("character set attribute requires a non-empty name")


class ColumnOptions:
    """Dialect-free declaration for backend-specific column options."""

    def column_definition_class(self) -> Type["ColumnDefinition"]:

        return ColumnDefinition

    def apply_to(self, column: "ColumnDefinition") -> None:
        """Transfer backend-specific fields onto *column*."""
