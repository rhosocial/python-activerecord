# src/rhosocial/activerecord/backend/suggestion/definitions/type_suggestion.py
"""Shared vocabulary for the four type-suggestion families.

The column-class, DDL data-type, adapter and function catalogues answer four
different questions, but they share one request shape and one fallback
vocabulary:

* a request carries facts only -- an optional key to narrow the answer and the
  properties the caller wants reported -- never a version, a dialect, a
  connection or SQL;
* a refusal names a :class:`TypeFallback` kind; the concrete spelling stays in
  ``reason``;
* a structural skip (no protocol) is a :class:`TypeSuggestionResolution` with
  ``implemented=False`` and no answer, never a value state.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar, Optional, Tuple

from .property import SuggestionPropertyReport, suggestion_property_reports


class TypeSuggestionProperty(str, Enum):
    """A property a caller may ask a type suggestion to report on."""

    __str__ = str.__str__

    #: Whether every framework-modelled key has an answer.
    COVERAGE = "coverage"
    #: Whether the returned table is a fresh object on every call.
    FRESHNESS = "freshness"
    #: Whether a declaration can be formatted by this dialect.
    RENDERABLE = "renderable"
    #: Whether the column class, declaration and adapter of one key agree.
    ROUND_TRIP = "round_trip"
    #: Whether the function set holds only supported names.
    CATALOGUE = "catalogue"
    #: Whether a named function survives the dialect's version window.
    VERSION_WINDOW = "version_window"


class TypeFallback(str, Enum):
    """The kind of mechanism a type refusal can point at.

    A member names *what* to try instead, never how it is spelled; the words
    live in ``reason``. This mirrors the other families' closed fallback
    vocabularies.
    """

    __str__ = str.__str__

    #: Carry the value as text (or a JSON document in text).
    TEXT_CARRIER = "text_carrier"
    #: Use a different column class for the same Python type.
    OTHER_COLUMN_CLASS = "other_column_class"
    #: Use a different storage declaration for the same Python type.
    OTHER_DECLARATION = "other_declaration"
    #: Use a different value adapter for the same Python type.
    OTHER_ADAPTER = "other_adapter"
    #: Do not convert: let the driver bind the value natively.
    NATIVE_PASSTHROUGH = "native_passthrough"
    #: Upgrade the server to a version that has the mechanism.
    NEWER_VERSION = "newer_version"
    #: Supply the declaration explicitly (``UseColumnType`` / ``UseSqlType`` /
    #: ``UseAdapter``).
    SUPPLY_DECLARATION = "supply_declaration"


def normalise_properties(
    properties: Tuple[Any, ...], allowed: Tuple[Any, ...]
) -> Tuple[Any, ...]:
    """Coerce to the family enum and reject a property the request lacks."""
    normalised = tuple(TypeSuggestionProperty(item) if isinstance(item, str) else item for item in properties)
    unknown = [item for item in normalised if item not in allowed]
    if unknown:
        raise ValueError(
            f"properties {unknown!r} are not declared by this request; "
            f"it knows {list(allowed)!r}"
        )
    return normalised


def type_property_reports(
    requested: Tuple[TypeSuggestionProperty, ...],
    honoured: Tuple[TypeSuggestionProperty, ...],
    reasons: Optional[dict] = None,
) -> Tuple[SuggestionPropertyReport, ...]:
    """One report per requested property, using the shared report helper."""
    return suggestion_property_reports(
        requested=[item.value for item in requested],
        honoured=[item.value for item in honoured],
        reasons={key.value if isinstance(key, TypeSuggestionProperty) else key: text
                for key, text in (reasons or {}).items()},
    )


@dataclass(frozen=True)
class TypeSuggestionRequest:
    """The facts shared by every type-suggestion request.

    ``requested`` is empty when the caller wants no property reports. A
    subclass declares ``PROPERTIES`` -- the properties it can report -- and a
    request may only narrow that set.
    """

    requested: Tuple[TypeSuggestionProperty, ...] = ()
    PROPERTIES: ClassVar[Tuple[TypeSuggestionProperty, ...]] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "requested",
            normalise_properties(tuple(self.requested), self.PROPERTIES),
        )


@dataclass(frozen=True)
class PythonTypeRequest(TypeSuggestionRequest):
    """A request that may narrow the table to one Python type."""

    python_type: Optional[type] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.python_type is not None and not isinstance(self.python_type, type):
            raise TypeError(f"python_type must be a type or None, got {self.python_type!r}")


@dataclass(frozen=True)
class TypeSuggestionResolution:
    """Whether a dialect has a type-suggestion decision point, and its answer.

    This is the only place a structural skip is expressed: ``implemented=False``
    means "this backend has no such decision point" and carries no answer. It is
    never spelled as an ``absent`` suggestion value.
    """

    implemented: bool
    answer: Optional[Any] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


def check_answer_shape(
    status: Any,
    state: Any,
    payload_present: bool,
    alternatives: Tuple[Any, ...],
    reason: str,
    chosen: Any = None,
    refusal_may_carry_payload: bool = False,
) -> None:
    """Enforce the outer invariants every suggestion value shares.

    ``status``/``state`` come from the shared vocabulary; ``payload_present``
    says whether the answer carries its payload. A refusal is an absent value
    that names alternatives and a reason; a valued answer is satisfied. A
    collection answer may keep its catalogue on a refusal as context, which
    ``refusal_may_carry_payload`` allows.
    """
    from .state import SuggestionAnswerStatus, SuggestionValueState

    if not isinstance(status, SuggestionAnswerStatus):
        raise ValueError(f"status must be a SuggestionAnswerStatus, got {status!r}")
    if not isinstance(state, SuggestionValueState):
        raise ValueError(f"state must be a SuggestionValueState, got {state!r}")
    valued = state is SuggestionValueState.VALUED
    if valued != payload_present:
        raise ValueError(
            "a valued answer carries its payload and a carried payload is valued: "
            f"got state={state!r}, payload_present={payload_present!r}"
        )
    if valued and status is not SuggestionAnswerStatus.SATISFIED:
        raise ValueError("a valued answer is satisfied")
    if status is SuggestionAnswerStatus.SATISFIED and valued and alternatives:
        raise ValueError("a satisfied answer carries no alternatives")
    if status is SuggestionAnswerStatus.REFUSED:
        if state is not SuggestionValueState.ABSENT:
            raise ValueError("a refusal is an absent value")
        if payload_present and not refusal_may_carry_payload:
            raise ValueError("a refusal carries no payload")
        if not alternatives:
            raise ValueError("a refusal names its alternatives")
        if not reason:
            raise ValueError("a refusal explains why")
    if chosen is not None and chosen in alternatives:
        raise ValueError("the chosen answer is not one of its own alternatives")


__all__ = [
    "TypeFallback",
    "TypeSuggestionProperty",
    "TypeSuggestionRequest",
    "PythonTypeRequest",
    "TypeSuggestionResolution",
    "check_answer_shape",
    "normalise_properties",
    "type_property_reports",
]
