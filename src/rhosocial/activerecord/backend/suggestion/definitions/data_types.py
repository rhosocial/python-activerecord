# src/rhosocial/activerecord/backend/suggestion/definitions/data_types.py
"""Request, entry and value definitions for the DDL data-type suggestions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple, TYPE_CHECKING

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .type_suggestion import (
    PythonTypeRequest,
    TypeFallback,
    TypeSuggestionProperty,
    TypeSuggestionRequest,
    check_answer_shape,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.types._base import DataType


@dataclass(frozen=True)
class DataTypeRequest(PythonTypeRequest):
    """Ask the DDL declaration table, optionally for one annotation."""

    PROPERTIES = (
        TypeSuggestionProperty.COVERAGE,
        TypeSuggestionProperty.RENDERABLE,
        TypeSuggestionProperty.FRESHNESS,
    )


@dataclass(frozen=True)
class SpecificDataTypeRequest(PythonTypeRequest):
    """Ask the backend-owned declaration table, optionally for one type."""

    PROPERTIES = (
        TypeSuggestionProperty.RENDERABLE,
        TypeSuggestionProperty.FRESHNESS,
    )


@dataclass(frozen=True)
class SubstituteTypeRequest(TypeSuggestionRequest):
    """Ask what this backend stores for a concept it cannot format."""

    concept: Optional[str] = None
    PROPERTIES = (TypeSuggestionProperty.RENDERABLE,)

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.concept is not None and not isinstance(self.concept, str):
            raise TypeError(f"concept must be a string or None, got {self.concept!r}")


@dataclass(frozen=True)
class DataTypeEntry:
    """One key's answer in a data-type table."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    value: Optional["DataType"] = None
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        check_answer_shape(
            self.status,
            self.state,
            self.value is not None,
            self.alternatives,
            self.reason,
        )
        if (
            self.status is SuggestionAnswerStatus.SATISFIED
            and self.state is not SuggestionValueState.VALUED
            and self.alternatives
        ):
            raise ValueError("only a refusal names alternatives")

    @classmethod
    def valued(cls, value: "DataType") -> "DataTypeEntry":
        """An entry that carries a declaration."""
        return cls(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.VALUED, value)

    @classmethod
    def absent(cls) -> "DataTypeEntry":
        """An entry with a decision point but no declaration."""
        return cls(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)

    @classmethod
    def refused(
        cls, alternatives: Tuple[TypeFallback, ...], reason: str
    ) -> "DataTypeEntry":
        """An entry that names what to try instead and why."""
        return cls(
            SuggestionAnswerStatus.REFUSED,
            SuggestionValueState.ABSENT,
            alternatives=alternatives,
            reason=reason,
        )


def _check_table(table: Mapping[Any, DataTypeEntry]) -> None:
    if not isinstance(table, Mapping):
        raise TypeError(f"table must be a mapping, got {type(table).__name__}")
    for key, entry in table.items():
        if not isinstance(entry, DataTypeEntry):
            raise TypeError(
                f"table[{key!r}] must be a DataTypeEntry, got {type(entry).__name__}"
            )


@dataclass(frozen=True)
class DataTypeSuggestion:
    """The storage declaration suggested for each framework-modelled type."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[type, DataTypeEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        check_answer_shape(
            self.status, self.state, bool(self.table), self.alternatives, self.reason
        )

    def verdict(self, item: type) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one type; absent when unlisted."""
        entry = self.table.get(item)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)


@dataclass(frozen=True)
class SpecificDataTypeSuggestion:
    """Storage declarations for this backend's own value classes.

    Every entry is a real declaration: a backend-owned key it cannot format
    does not belong in this table.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[type, DataTypeEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        if any(entry.value is None for entry in self.table.values()):
            raise ValueError("a specific data-type entry names a declaration")
        check_answer_shape(
            self.status, self.state, bool(self.table), self.alternatives, self.reason
        )

    def verdict(self, item: type) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one type; absent when unlisted."""
        entry = self.table.get(item)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)


@dataclass(frozen=True)
class SubstituteTypeEntry:
    """One concept's substitute answer: the concept it names and its class."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    concept: str
    value: Optional[type] = None
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.concept:
            raise ValueError("a substitute entry names its concept")
        if self.value is not None and not isinstance(self.value, type):
            raise TypeError(f"value must be a type or None, got {self.value!r}")
        check_answer_shape(
            self.status,
            self.state,
            self.value is not None,
            self.alternatives,
            self.reason,
        )
        if (
            self.status is SuggestionAnswerStatus.SATISFIED
            and self.state is not SuggestionValueState.VALUED
            and self.alternatives
        ):
            raise ValueError("only a refusal names alternatives")

    @classmethod
    def for_concept(
        cls,
        concept: str,
        value: Optional[type] = None,
        alternatives: Tuple[TypeFallback, ...] = (),
        reason: str = "",
    ) -> "SubstituteTypeEntry":
        """An entry for one concept: valued, refused, or absent with a reason."""
        if value is not None:
            return cls(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.VALUED,
                concept=concept,
                value=value,
            )
        if alternatives:
            return cls(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                concept=concept,
                alternatives=alternatives,
                reason=reason,
            )
        return cls(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            concept=concept,
            reason=reason,
        )


@dataclass(frozen=True)
class SubstituteTypeSuggestion:
    """Concept-name -> class this backend stores when it cannot format the concept."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    mapping: Mapping[str, SubstituteTypeEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.mapping, Mapping):
            raise TypeError(f"mapping must be a mapping, got {type(self.mapping).__name__}")
        for concept, entry in self.mapping.items():
            if not isinstance(entry, SubstituteTypeEntry):
                raise TypeError(
                    f"mapping[{concept!r}] must be a SubstituteTypeEntry, "
                    f"got {type(entry).__name__}"
                )
            if entry.concept != concept:
                raise ValueError(
                    f"mapping key {concept!r} and entry concept {entry.concept!r} disagree"
                )
        object.__setattr__(self, "mapping", dict(self.mapping))
        check_answer_shape(
            self.status,
            self.state,
            bool(self.mapping),
            self.alternatives,
            self.reason,
        )

    def verdict(self, concept: str) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one concept; absent when unlisted."""
        entry = self.mapping.get(concept)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)


def data_type_answer(
    table: Mapping[type, DataTypeEntry],
    request: PythonTypeRequest,
    value_cls: type = DataTypeSuggestion,
    property_reports: Tuple[SuggestionPropertyReport, ...] = (),
):
    """Create an outer data-type answer from a table and the request that narrowed it."""
    entries = dict(table)
    if request.python_type is not None:
        entry = entries.get(request.python_type)
        if entry is None:
            return value_cls(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.ABSENT,
                {},
                property_reports=property_reports,
            )
        entries = {request.python_type: entry}
        if entry.status is SuggestionAnswerStatus.REFUSED:
            return value_cls(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                entries,
                entry.alternatives,
                entry.reason,
                property_reports,
            )
    if not entries:
        return value_cls(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            {},
            property_reports=property_reports,
        )
    return value_cls(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        entries,
        property_reports=property_reports,
    )


def substitute_type_answer(
    mapping: Mapping[str, SubstituteTypeEntry],
    request: SubstituteTypeRequest,
    property_reports: Tuple[SuggestionPropertyReport, ...] = (),
) -> SubstituteTypeSuggestion:
    """Create the substitute answer from a mapping and the request that narrowed it."""
    entries = dict(mapping)
    if request.concept is not None:
        entry = entries.get(request.concept)
        if entry is None:
            return SubstituteTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.ABSENT,
                {},
                property_reports=property_reports,
            )
        entries = {request.concept: entry}
        if entry.status is SuggestionAnswerStatus.REFUSED:
            return SubstituteTypeSuggestion(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                entries,
                entry.alternatives,
                entry.reason,
                property_reports,
            )
    if not entries:
        return SubstituteTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            {},
            property_reports=property_reports,
        )
    return SubstituteTypeSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        entries,
        property_reports=property_reports,
    )


__all__ = [
    "DataTypeEntry",
    "DataTypeRequest",
    "DataTypeSuggestion",
    "SpecificDataTypeRequest",
    "SpecificDataTypeSuggestion",
    "SubstituteTypeEntry",
    "SubstituteTypeRequest",
    "SubstituteTypeSuggestion",
    "data_type_answer",
    "substitute_type_answer",
]
