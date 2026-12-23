# src/rhosocial/activerecord/backend/suggestion/definitions/string_concatenation.py
"""Request and value definitions for the string-concatenation suggestion.

One decision point: *how does this dialect join N text operands?* The answer is
a mechanism -- the ``||`` operator or a named function -- not a bare function
name. The mechanism vocabulary is closed; the function name is engine-open and
stays a non-empty string validated against the function catalogue by the shared
contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .property import SuggestionPropertyReport, suggestion_property_reports
from .state import SuggestionAnswerStatus, SuggestionValueState


class ConcatenationMechanism(str, Enum):
    """How a dialect joins text operands."""

    __str__ = str.__str__

    OPERATOR = "operator"  # a || b
    FUNCTION = "function"  # CONCAT(a, b)


class ConcatenationProperty(str, Enum):
    """A property the caller may ask the suggestion to report on."""

    __str__ = str.__str__

    MECHANISM = "mechanism"
    FUNCTION_NAME = "function_name"
    CATALOGUE_MEMBERSHIP = "catalogue_membership"
    OPERAND_COUNT = "operand_count"


@dataclass(frozen=True)
class StringConcatenationRequest:
    """The facts a concatenation suggestion is asked with."""

    operand_count: int = 2
    preferred: Optional[ConcatenationMechanism] = None
    strict: bool = False
    requested: Tuple[ConcatenationProperty, ...] = ()

    def __post_init__(self) -> None:
        if self.operand_count < 2:
            raise ValueError("concatenation needs at least two operands")
        if self.preferred is not None and not isinstance(
            self.preferred, ConcatenationMechanism
        ):
            raise ValueError(
                f"preferred must be a ConcatenationMechanism or None, got {self.preferred!r}"
            )
        requested = tuple(
            ConcatenationProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, ConcatenationProperty) for item in requested):
            raise ValueError(
                f"requested must hold ConcatenationProperty members, got {requested!r}"
            )
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class StringConcatenationSuggestion:
    """The chosen mechanism, or a refusal that names the available ones.

    Invariants, enforced here:

    * ``valued`` <=> ``mechanism`` is named;
    * ``FUNCTION`` => a non-empty ``function``; ``OPERATOR`` => no function;
    * a satisfied/valued answer carries no alternatives;
    * ``refused`` => ``absent``, no mechanism, non-empty alternatives and a
      reason;
    * the chosen mechanism is never repeated among its alternatives.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    mechanism: Optional[ConcatenationMechanism] = None
    function: Optional[str] = None
    alternatives: Tuple[ConcatenationMechanism, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.mechanism is not None and not isinstance(
            self.mechanism, ConcatenationMechanism
        ):
            raise ValueError(
                f"mechanism must be a ConcatenationMechanism or None, got {self.mechanism!r}"
            )
        for alternative in self.alternatives:
            if not isinstance(alternative, ConcatenationMechanism):
                raise ValueError(
                    f"alternatives must be ConcatenationMechanism members, got {alternative!r}"
                )
        if self.function is not None and (
            not isinstance(self.function, str) or not self.function
        ):
            raise ValueError(f"function must be a non-empty string or None, got {self.function!r}")
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.mechanism is not None):
            raise ValueError(
                "a valued answer names a mechanism and a named mechanism is valued: "
                f"got state={self.state!r}, mechanism={self.mechanism!r}"
            )
        if self.mechanism is ConcatenationMechanism.FUNCTION and not self.function:
            raise ValueError("a function mechanism names its function")
        if self.mechanism is ConcatenationMechanism.OPERATOR and self.function is not None:
            raise ValueError("the operator mechanism has no function name")
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.mechanism is not None:
                raise ValueError("a refusal names no mechanism")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.mechanism is not None and self.mechanism in self.alternatives:
            raise ValueError("the chosen mechanism is not one of its own alternatives")


@dataclass(frozen=True)
class StringConcatenationResolution:
    """Whether the dialect has the concatenation decision point, and its answer."""

    implemented: bool
    answer: Optional[StringConcatenationSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


def concatenation_answer(
    declared_function: Optional[str],
    request: StringConcatenationRequest,
    dialect_name: str,
) -> StringConcatenationSuggestion:
    """Answer one concatenation request from a dialect's declared function.

    ``declared_function`` is the named function the dialect renders, or
    ``None`` when it concatenates with ``||``. A preference the dialect cannot
    honour is refused under ``strict`` and downgraded -- with an
    ``honoured=False`` report -- otherwise.
    """
    has_function = isinstance(declared_function, str) and bool(declared_function)
    default = (
        ConcatenationMechanism.FUNCTION
        if has_function
        else ConcatenationMechanism.OPERATOR
    )
    preferred = request.preferred
    honoured_mechanism = preferred is None or preferred is default
    if honoured_mechanism:
        chosen: Optional[ConcatenationMechanism] = default
    else:
        chosen = None

    honoured = []
    reasons = {}
    for property_ in request.requested:
        if property_ is ConcatenationProperty.MECHANISM:
            if chosen is not None:
                honoured.append(property_.value)
            else:
                reasons[property_.value] = (
                    f"{dialect_name} cannot concatenate with {preferred.value}"
                )
        elif property_ is ConcatenationProperty.FUNCTION_NAME:
            if chosen is ConcatenationMechanism.FUNCTION:
                honoured.append(property_.value)
            elif chosen is ConcatenationMechanism.OPERATOR:
                honoured.append(property_.value)
            else:
                reasons[property_.value] = "no mechanism was chosen"
        elif property_ is ConcatenationProperty.CATALOGUE_MEMBERSHIP:
            if has_function:
                honoured.append(property_.value)
            else:
                reasons[property_.value] = (
                    f"{dialect_name} renders no concatenation function"
                )
        else:  # OPERAND_COUNT
            honoured.append(property_.value)
    reports = suggestion_property_reports(
        [property_.value for property_ in request.requested], honoured, reasons
    )

    if chosen is not None:
        return StringConcatenationSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            mechanism=chosen,
            function=declared_function if chosen is ConcatenationMechanism.FUNCTION else None,
            property_reports=reports,
        )
    if request.strict:
        return StringConcatenationSuggestion(
            SuggestionAnswerStatus.REFUSED,
            SuggestionValueState.ABSENT,
            alternatives=(default,),
            reason=(
                f"{dialect_name} cannot concatenate with {preferred.value}; "
                f"use {default.value}"
            ),
            property_reports=reports,
        )
    return StringConcatenationSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
        reason=(
            f"{dialect_name} cannot concatenate with {preferred.value}; "
            f"its default ({default.value}) stands"
        ),
        property_reports=reports,
    )


__all__ = [
    "ConcatenationMechanism",
    "ConcatenationProperty",
    "StringConcatenationRequest",
    "StringConcatenationResolution",
    "StringConcatenationSuggestion",
    "concatenation_answer",
]
