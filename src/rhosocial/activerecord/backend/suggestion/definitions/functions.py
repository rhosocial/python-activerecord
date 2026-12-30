# src/rhosocial/activerecord/backend/suggestion/definitions/functions.py
"""Request, entry and value definitions for the SQL-function catalogue."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import FrozenSet, Mapping, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .type_suggestion import (
    TypeSuggestionProperty,
    TypeSuggestionRequest,
    check_answer_shape,
)


@dataclass(frozen=True)
class FunctionRequest(TypeSuggestionRequest):
    """Ask the function catalogue, optionally naming functions to explain.

    ``functions`` is empty when the caller only wants the catalogue. A named
    function gets an entry even when it is absent, so "not in the set" can
    carry a reason (a version window, an extension, a different spelling).
    """

    functions: Tuple[str, ...] = ()
    PROPERTIES = (
        TypeSuggestionProperty.CATALOGUE,
        TypeSuggestionProperty.VERSION_WINDOW,
    )

    def __post_init__(self) -> None:
        super().__post_init__()
        for name in self.functions:
            if not isinstance(name, str) or not name:
                raise TypeError(f"a function name is a non-empty string, got {name!r}")
        object.__setattr__(self, "functions", tuple(dict.fromkeys(self.functions)))


@dataclass(frozen=True)
class FunctionEntry:
    """One requested function name: present in the catalogue, or why not."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    alternatives: Tuple[str, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")


@dataclass(frozen=True)
class FunctionSuggestion:
    """The SQL functions this dialect formats.

    ``functions`` is the **supported set** -- the names this dialect can format
    here -- and stays the field every existing consumer reads. ``entries`` holds
    only the names the caller asked about; ``state`` no longer has a
    ``no-protocol`` member, because a backend without a catalogue is a
    structural skip in the resolution layer.
    """

    functions: FrozenSet[str]
    status: SuggestionAnswerStatus = SuggestionAnswerStatus.SATISFIED
    state: SuggestionValueState = None  # derived when omitted
    entries: Mapping[str, FunctionEntry] = field(default_factory=dict)
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.state is None:
            object.__setattr__(
                self,
                "state",
                SuggestionValueState.VALUED
                if self.functions
                else SuggestionValueState.ABSENT,
            )
        if not isinstance(self.functions, frozenset):
            object.__setattr__(self, "functions", frozenset(self.functions))
        for name in self.functions:
            if not isinstance(name, str) or not name:
                raise TypeError(f"a function name is a non-empty string, got {name!r}")
        for name, entry in self.entries.items():
            if not isinstance(name, str) or not name:
                raise TypeError(f"an entry key is a non-empty string, got {name!r}")
            if not isinstance(entry, FunctionEntry):
                raise TypeError(
                    f"entries[{name!r}] must be a FunctionEntry, got {type(entry).__name__}"
                )
        object.__setattr__(self, "entries", dict(self.entries))
        check_answer_shape(
            self.status,
            self.state,
            bool(self.functions),
            self.alternatives,
            self.reason,
            refusal_may_carry_payload=True,
        )
        if self.state is SuggestionValueState.VALUED and not self.functions:
            raise ValueError("a valued catalogue names at least one function")

    def __contains__(self, name: str) -> bool:
        """Answer membership directly, so ``"concat" in suggestion`` works."""
        return name in self.functions


def function_answer(
    functions,
    entries: Mapping[str, FunctionEntry],
    request: FunctionRequest,
    property_reports: Tuple[SuggestionPropertyReport, ...] = (),
) -> FunctionSuggestion:
    """Create the catalogue answer, explaining every name the request named."""
    supported = frozenset(functions)
    selected = {}
    for name in request.functions:
        entry = entries.get(name)
        if entry is None:
            if name in supported:
                entry = FunctionEntry(
                    SuggestionAnswerStatus.SATISFIED, SuggestionValueState.VALUED
                )
            else:
                entry = FunctionEntry(
                    SuggestionAnswerStatus.SATISFIED,
                    SuggestionValueState.ABSENT,
                    reason="not rendered by this dialect",
                )
        selected[name] = entry
    if len(selected) == 1:
        entry = next(iter(selected.values()))
        if entry.status is SuggestionAnswerStatus.REFUSED:
            return FunctionSuggestion(
                supported,
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                entries=selected,
                alternatives=entry.alternatives,
                reason=entry.reason,
                property_reports=property_reports,
            )
    return FunctionSuggestion(
        supported,
        status=SuggestionAnswerStatus.SATISFIED,
        state=(
            SuggestionValueState.VALUED
            if supported
            else SuggestionValueState.ABSENT
        ),
        entries=selected,
        property_reports=property_reports,
    )


__all__ = ["FunctionEntry", "FunctionRequest", "FunctionSuggestion", "function_answer"]
