# src/rhosocial/activerecord/backend/suggestion/definitions/create_table_layout.py
"""Request and value definitions for the CREATE TABLE layout suggestion.

One decision point: *can this dialect put indexes and comments inline in one
CREATE TABLE statement, or must they be separate statements?* The request
carries facts only -- whether the table has indexes and comments, and which
properties the caller wants reported. The dialect reads its own capability
switches; version, connection and SQL text never enter the request.

A backend that cannot render a table of this shape at all is a structural skip
in ``CreateTableLayoutResolution``, not an ``absent`` value with a private
``no-protocol`` word.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import ClassVar, Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState


class CreateTableLayoutStrategy(str, Enum):
    """How the statements of one table are laid out."""

    __str__ = str.__str__

    #: Everything the dialect supports fits in one CREATE TABLE statement.
    SINGLE = "single"
    #: Indexes and comments are emitted as their own statements.
    SPLIT = "split"


class CreateTableLayoutProperty(str, Enum):
    """A property the caller may ask the layout suggestion to report on."""

    __str__ = str.__str__

    INLINE_INDEX = "inline_index"
    INLINE_COMMENT = "inline_comment"


@dataclass(frozen=True)
class CreateTableLayoutRequest:
    """The facts every dialect can be asked the same question with."""

    has_indexes: bool = False
    has_comments: bool = False
    requested: Tuple[CreateTableLayoutProperty, ...] = ()
    PROPERTIES: ClassVar[Tuple[CreateTableLayoutProperty, ...]] = (
        CreateTableLayoutProperty.INLINE_INDEX,
        CreateTableLayoutProperty.INLINE_COMMENT,
    )

    def __post_init__(self) -> None:
        requested = tuple(
            CreateTableLayoutProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        unknown = [item for item in requested if item not in self.PROPERTIES]
        if unknown:
            raise ValueError(
                f"properties {unknown!r} are not declared by this request; "
                f"it knows {list(self.PROPERTIES)!r}"
            )
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class CreateTableLayoutSuggestion:
    """A chosen layout, or a refusal with alternatives.

    Invariants, enforced here so no backend can express a half-answer:

    * ``valued`` <=> ``strategy`` is named, and a named strategy is satisfied;
    * ``SINGLE`` => both inline flags; ``SPLIT`` => not both flags;
    * an ``absent`` answer names no strategy and sets both flags false;
    * ``refused`` is ``absent``, names no strategy, and names alternatives and
      a reason;
    * the chosen strategy is never repeated among its alternatives.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    strategy: Optional[CreateTableLayoutStrategy] = None
    inline_index: bool = False
    inline_comment: bool = False
    alternatives: Tuple[CreateTableLayoutStrategy, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.strategy is not None and not isinstance(
            self.strategy, CreateTableLayoutStrategy
        ):
            raise ValueError(
                f"strategy must be a CreateTableLayoutStrategy or None, "
                f"got {self.strategy!r}"
            )
        for alternative in self.alternatives:
            if not isinstance(alternative, CreateTableLayoutStrategy):
                raise ValueError(
                    f"alternatives must be CreateTableLayoutStrategy members, "
                    f"got {alternative!r}"
                )
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.strategy is not None):
            raise ValueError(
                "a valued answer names a strategy and a named strategy is valued: "
                f"got state={self.state!r}, strategy={self.strategy!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.strategy is CreateTableLayoutStrategy.SINGLE:
            if not (self.inline_index and self.inline_comment):
                raise ValueError("a single-statement layout inlines indexes and comments")
        if self.strategy is CreateTableLayoutStrategy.SPLIT:
            if self.inline_index and self.inline_comment:
                raise ValueError("a split layout cannot inline both indexes and comments")
        if self.state is SuggestionValueState.ABSENT and (self.inline_index or self.inline_comment):
            raise ValueError("an absent layout inlines nothing")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.strategy is not None:
                raise ValueError("a refusal names no strategy")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.strategy is not None and self.strategy in self.alternatives:
            raise ValueError("the chosen strategy is not one of its own alternatives")


@dataclass(frozen=True)
class CreateTableLayoutResolution:
    """Whether the dialect has the layout decision point, and its answer."""

    implemented: bool
    answer: Optional[CreateTableLayoutSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "CreateTableLayoutProperty",
    "CreateTableLayoutRequest",
    "CreateTableLayoutResolution",
    "CreateTableLayoutStrategy",
    "CreateTableLayoutSuggestion",
]
