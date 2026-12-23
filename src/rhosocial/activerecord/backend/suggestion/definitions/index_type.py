# src/rhosocial/activerecord/backend/suggestion/definitions/index_type.py
"""Request and value definitions for the index-type suggestion.

One decision point: *which index access methods (``USING`` clause values) does
this dialect offer, and which one should a caller asking for a method get?*
Access-method names are engine-open vocabulary, so they stay strings -- but
they are normalised, deduplicated and never empty.

``published`` is gone: a backend with no catalogue does not implement the
protocol (a structural skip), or answers an absent value with a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState


class IndexTypeProperty(str, Enum):
    """A property the caller may ask the index-type suggestion to report on."""

    __str__ = str.__str__

    TYPES = "types"
    USING_CLAUSE = "using_clause"


class IndexTypeVerdict(str, Enum):
    """The closed answer for one access-method name."""

    __str__ = str.__str__

    LISTED = "listed"
    UNLISTED = "unlisted"
    ABSENT = "absent"  # no catalogue at all: a structural fact, not a value state


@dataclass(frozen=True)
class IndexTypeRequest:
    """The facts an index-type suggestion is asked with.

    ``kind`` optionally narrows the catalogue to one index kind (``FULLTEXT``,
    ``SPATIAL``, ...); ``preferred`` is the access method the caller wants.
    """

    kind: Optional[str] = None
    preferred: Optional[str] = None
    strict: bool = False
    requested: Tuple[IndexTypeProperty, ...] = ()

    def __post_init__(self) -> None:
        for name, value in (("kind", self.kind), ("preferred", self.preferred)):
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError(f"{name} must be a non-empty string or None, got {value!r}")
        requested = tuple(
            IndexTypeProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, IndexTypeProperty) for item in requested):
            raise ValueError(f"requested must hold IndexTypeProperty members, got {requested!r}")
        object.__setattr__(self, "requested", requested)


def normalize_index_types(types) -> Tuple[str, ...]:
    """Uppercase, de-duplicate and validate access-method names."""
    normalized = []
    for name in types:
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"an index type name is a non-empty string, got {name!r}")
        upper = name.strip().upper()
        if upper not in normalized:
            normalized.append(upper)
    return tuple(normalized)


@dataclass(frozen=True)
class IndexTypeSuggestion:
    """The catalogue of access methods, the chosen one, or a refusal.

    Invariants, enforced here:

    * ``types`` members are non-empty, uppercased and unique;
    * ``valued`` <=> ``type`` is named, and a named type is in ``types``;
    * ``refused`` => ``absent``, no type, non-empty alternatives that are a
      subset of ``types``, and a reason;
    * an ``absent`` answer with an empty catalogue explains why;
    * the chosen type is never repeated among its alternatives.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    types: Tuple[str, ...] = ()
    type: Optional[str] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "types", normalize_index_types(self.types))
        object.__setattr__(
            self, "alternatives", normalize_index_types(self.alternatives)
        )
        if self.type is not None:
            object.__setattr__(self, "type", normalize_index_types((self.type,))[0])
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.type is not None):
            raise ValueError(
                "a valued answer names a type and a named type is valued: "
                f"got state={self.state!r}, type={self.type!r}"
            )
        if self.type is not None and self.type not in self.types:
            raise ValueError("a chosen index type is one of the dialect's types")
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.type is not None:
                raise ValueError("a refusal names no type")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if any(item not in self.types for item in self.alternatives):
                raise ValueError("a refusal's alternatives are types the dialect has")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.state is SuggestionValueState.ABSENT and not self.types and not self.reason:
            raise ValueError("an empty index-type catalogue explains why")
        if self.type is not None and self.type in self.alternatives:
            raise ValueError("the chosen type is not one of its own alternatives")

    def listed(self, name: str) -> bool:
        """Whether *name* is a declared member (case-insensitive)."""
        return name.upper() in self.types

    def verdict(self, name: str) -> IndexTypeVerdict:
        """The typed verdict for one access-method name."""
        if not self.types:
            return IndexTypeVerdict.ABSENT
        return IndexTypeVerdict.LISTED if self.listed(name) else IndexTypeVerdict.UNLISTED


@dataclass(frozen=True)
class IndexTypeResolution:
    """Whether the dialect has the index-type decision point, and its answer."""

    implemented: bool
    answer: Optional[IndexTypeSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "IndexTypeProperty",
    "IndexTypeRequest",
    "IndexTypeResolution",
    "IndexTypeSuggestion",
    "IndexTypeVerdict",
    "normalize_index_types",
]
