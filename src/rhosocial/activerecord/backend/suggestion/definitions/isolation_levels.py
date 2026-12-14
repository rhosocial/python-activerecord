# src/rhosocial/activerecord/backend/suggestion/definitions/isolation_levels.py
"""Request and value definitions for the isolation-level suggestion.

One decision point: *which transaction isolation levels can this dialect
request, and which one should a caller asking for a level get?* The collection
is the dialect's own; the caller's preference is answered against it.

``published`` is gone: a backend with no collection either does not implement
the protocol (a structural skip) or answers an absent value with a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from ...transaction import IsolationLevel
from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState


class IsolationProperty(str, Enum):
    """A property the caller may ask the isolation suggestion to report on."""

    __str__ = str.__str__

    LEVEL = "level"
    LEVELS = "levels"
    BEGIN_CLAUSE = "begin_clause"


class IsolationVerdict(str, Enum):
    """The closed answer for one level in a collection."""

    __str__ = str.__str__

    LISTED = "listed"
    UNLISTED = "unlisted"
    ABSENT = "absent"  # no collection at all: a structural fact, not a value state


@dataclass(frozen=True)
class IsolationLevelsRequest:
    """The facts an isolation-level suggestion is asked with."""

    preferred: Optional[IsolationLevel] = None
    strict: bool = False
    requested: Tuple[IsolationProperty, ...] = ()

    def __post_init__(self) -> None:
        if self.preferred is not None and not isinstance(self.preferred, IsolationLevel):
            raise ValueError(f"preferred must be an IsolationLevel or None, got {self.preferred!r}")
        requested = tuple(
            IsolationProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, IsolationProperty) for item in requested):
            raise ValueError(f"requested must hold IsolationProperty members, got {requested!r}")
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class IsolationLevelsSuggestion:
    """The supported set, the level chosen for a preference, or a refusal.

    Invariants, enforced here:

    * ``levels`` holds unique ``IsolationLevel`` members;
    * ``valued`` <=> ``level`` is named, and a named level is in ``levels``;
    * ``refused`` => ``absent``, no level, non-empty alternatives that are a
      subset of ``levels``, and a reason;
    * an ``absent`` answer with an empty ``levels`` explains why;
    * the chosen level is never repeated among its alternatives.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    levels: Tuple[IsolationLevel, ...] = ()
    level: Optional[IsolationLevel] = None
    alternatives: Tuple[IsolationLevel, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        for item in self.levels:
            if not isinstance(item, IsolationLevel):
                raise ValueError(f"levels must hold IsolationLevel members, got {item!r}")
        if len(set(self.levels)) != len(self.levels):
            raise ValueError("levels must not repeat")
        if self.level is not None and not isinstance(self.level, IsolationLevel):
            raise ValueError(f"level must be an IsolationLevel or None, got {self.level!r}")
        for alternative in self.alternatives:
            if not isinstance(alternative, IsolationLevel):
                raise ValueError(
                    f"alternatives must be IsolationLevel members, got {alternative!r}"
                )
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.level is not None):
            raise ValueError(
                "a valued answer names a level and a named level is valued: "
                f"got state={self.state!r}, level={self.level!r}"
            )
        if self.level is not None and self.level not in self.levels:
            raise ValueError("a chosen level is one of the dialect's levels")
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.level is not None:
                raise ValueError("a refusal names no level")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if any(item not in self.levels for item in self.alternatives):
                raise ValueError("a refusal's alternatives are levels the dialect has")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if (
            self.state is SuggestionValueState.ABSENT
            and not self.levels
            and not self.reason
        ):
            raise ValueError("an empty level collection explains why")
        if self.level is not None and self.level in self.alternatives:
            raise ValueError("the chosen level is not one of its own alternatives")

    def listed(self, level: IsolationLevel) -> bool:
        """Whether *level* is a declared member of this collection."""
        return level in self.levels

    def verdict(self, level: IsolationLevel) -> IsolationVerdict:
        """The typed verdict for one level."""
        if not self.levels:
            return IsolationVerdict.ABSENT
        return IsolationVerdict.LISTED if self.listed(level) else IsolationVerdict.UNLISTED


@dataclass(frozen=True)
class IsolationLevelsResolution:
    """Whether the dialect has the isolation decision point, and its answer."""

    implemented: bool
    answer: Optional[IsolationLevelsSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "IsolationLevelsRequest",
    "IsolationLevelsResolution",
    "IsolationLevelsSuggestion",
    "IsolationProperty",
    "IsolationVerdict",
]
