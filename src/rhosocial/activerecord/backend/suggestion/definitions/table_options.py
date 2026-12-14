# src/rhosocial/activerecord/backend/suggestion/definitions/table_options.py
"""Request and value definitions for CREATE TABLE option suggestions.

Two decision points live here, each with one request, one value and one
resolution:

* storage engine -- which engine this dialect recommends for a table shape;
* text encoding -- which charset/collation it recommends.

A backend answer is a value (frozen dataclass), pure and zero-I/O. The caller
owns the decision; nothing here renders SQL.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .table_lifecycle import TableKind


class StorageEngineProperty(str, Enum):
    """A storage-engine property a caller may ask to be reported."""

    __str__ = str.__str__

    TRANSACTIONAL = "transactional"
    FOREIGN_KEYS = "foreign_keys"
    ROW_LOCKS = "row_locks"
    CRASH_SAFE = "crash_safe"


@dataclass(frozen=True)
class StorageEngineProfile:
    """One engine and the properties it offers.

    ``engine`` is an engine identifier, so it stays a string; the properties
    are closed booleans rather than free-form words.
    """

    engine: str
    transactional: bool = False
    foreign_keys: bool = False
    row_locks: bool = False
    crash_safe: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.engine, str) or not self.engine:
            raise ValueError("an engine profile names a non-empty engine")

    def satisfies(self, request: "StorageEngineRequest") -> bool:
        """Whether this profile meets every need the request states."""
        if request.needs_transactions and not self.transactional:
            return False
        if request.needs_foreign_keys and not self.foreign_keys:
            return False
        if request.needs_row_locks and not self.row_locks:
            return False
        return True


@dataclass(frozen=True)
class StorageEngineRequest:
    """The facts a storage-engine suggestion is asked with."""

    table_kind: TableKind = TableKind.REGULAR
    needs_transactions: bool = True
    needs_foreign_keys: bool = False
    needs_row_locks: bool = False
    requested: Tuple[StorageEngineProperty, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.table_kind, TableKind):
            raise ValueError(f"table_kind must be a TableKind, got {self.table_kind!r}")
        requested = tuple(
            StorageEngineProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, StorageEngineProperty) for item in requested):
            raise ValueError(f"requested must hold StorageEngineProperty members, got {requested!r}")
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class StorageEngineSuggestion:
    """The chosen engine profile, or a refusal with alternatives."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    selected: Optional[StorageEngineProfile] = None
    alternatives: Tuple[StorageEngineProfile, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.selected is not None and not isinstance(self.selected, StorageEngineProfile):
            raise ValueError(f"selected must be a StorageEngineProfile, got {self.selected!r}")
        for alternative in self.alternatives:
            if not isinstance(alternative, StorageEngineProfile):
                raise ValueError(
                    f"alternatives must be StorageEngineProfile values, got {alternative!r}"
                )
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.selected is not None):
            raise ValueError(
                "a valued answer selects a profile and a selected profile is valued: "
                f"got state={self.state!r}, selected={self.selected!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.selected is not None:
                raise ValueError("a refusal selects no profile")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.selected is not None and self.selected in self.alternatives:
            raise ValueError("the selected profile is not one of its own alternatives")


@dataclass(frozen=True)
class StorageEngineResolution:
    """Whether the dialect has the storage-engine decision point, and its answer."""

    implemented: bool
    answer: Optional[StorageEngineSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


class TextEncodingProperty(str, Enum):
    """A text-encoding property a caller may ask to be reported."""

    __str__ = str.__str__

    CHARSET = "charset"
    COLLATION = "collation"
    SUPPLEMENTARY_PLANES = "supplementary_planes"


@dataclass(frozen=True)
class TextEncodingProfile:
    """One charset/collation pair and what it can carry."""

    charset: str
    collation: Optional[str] = None
    supplementary_planes: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.charset, str) or not self.charset:
            raise ValueError("a text-encoding profile names a non-empty charset")
        if self.collation is not None and not isinstance(self.collation, str):
            raise ValueError(f"collation must be a string or None, got {self.collation!r}")


@dataclass(frozen=True)
class TextEncodingRequest:
    """The facts a text-encoding suggestion is asked with."""

    requires_supplementary_planes: bool = True
    requested: Tuple[TextEncodingProperty, ...] = ()

    def __post_init__(self) -> None:
        requested = tuple(
            TextEncodingProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, TextEncodingProperty) for item in requested):
            raise ValueError(f"requested must hold TextEncodingProperty members, got {requested!r}")
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class TextEncodingSuggestion:
    """The chosen encoding profile, or a refusal with alternatives."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    selected: Optional[TextEncodingProfile] = None
    alternatives: Tuple[TextEncodingProfile, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.selected is not None and not isinstance(self.selected, TextEncodingProfile):
            raise ValueError(f"selected must be a TextEncodingProfile, got {self.selected!r}")
        for alternative in self.alternatives:
            if not isinstance(alternative, TextEncodingProfile):
                raise ValueError(
                    f"alternatives must be TextEncodingProfile values, got {alternative!r}"
                )
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.selected is not None):
            raise ValueError(
                "a valued answer selects a profile and a selected profile is valued: "
                f"got state={self.state!r}, selected={self.selected!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.selected is not None:
                raise ValueError("a refusal selects no profile")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.selected is not None and self.selected in self.alternatives:
            raise ValueError("the selected profile is not one of its own alternatives")


@dataclass(frozen=True)
class TextEncodingResolution:
    """Whether the dialect has the text-encoding decision point, and its answer."""

    implemented: bool
    answer: Optional[TextEncodingSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "StorageEngineProfile",
    "StorageEngineProperty",
    "StorageEngineRequest",
    "StorageEngineResolution",
    "StorageEngineSuggestion",
    "TextEncodingProfile",
    "TextEncodingProperty",
    "TextEncodingRequest",
    "TextEncodingResolution",
    "TextEncodingSuggestion",
]
