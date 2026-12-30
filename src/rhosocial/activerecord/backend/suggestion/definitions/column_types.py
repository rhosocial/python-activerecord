# src/rhosocial/activerecord/backend/suggestion/definitions/column_types.py
"""Request, entry and value definitions for the column-type suggestions.

The table is keyed by Python type and each entry answers for one key: it
carries the suggested ``ColumnBase`` subclass, or an explicit refusal with a
typed fallback and a reason. The outer value repeats the entry's status when
the request narrowed the answer to one key.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple, Type, TYPE_CHECKING

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .type_suggestion import (
    PythonTypeRequest,
    TypeFallback,
    TypeSuggestionProperty,
    check_answer_shape,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.column_types.column_types import ColumnBase


@dataclass(frozen=True)
class ColumnTypeRequest(PythonTypeRequest):
    """Ask the column-class table, optionally for one annotation."""

    PROPERTIES = (
        TypeSuggestionProperty.COVERAGE,
        TypeSuggestionProperty.FRESHNESS,
        TypeSuggestionProperty.ROUND_TRIP,
    )


@dataclass(frozen=True)
class SpecificColumnTypeRequest(PythonTypeRequest):
    """Ask the backend-owned column-class table, optionally for one type."""

    PROPERTIES = (
        TypeSuggestionProperty.FRESHNESS,
        TypeSuggestionProperty.ROUND_TRIP,
    )


@dataclass(frozen=True)
class ColumnTypeEntry:
    """One key's answer in a column-type table."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    value: Optional[Type["ColumnBase"]] = None
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        if self.value is not None and not isinstance(self.value, type):
            raise TypeError(f"value must be a column class or None, got {self.value!r}")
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
    def valued(cls, value: Type["ColumnBase"]) -> "ColumnTypeEntry":
        """An entry that carries a column class."""
        return cls(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.VALUED, value)

    @classmethod
    def absent(cls) -> "ColumnTypeEntry":
        """An entry with a decision point but no column class."""
        return cls(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)

    @classmethod
    def refused(
        cls, alternatives: Tuple[TypeFallback, ...], reason: str
    ) -> "ColumnTypeEntry":
        """An entry that names what to try instead and why."""
        return cls(
            SuggestionAnswerStatus.REFUSED,
            SuggestionValueState.ABSENT,
            alternatives=alternatives,
            reason=reason,
        )


def _check_table(table: Mapping[Any, ColumnTypeEntry]) -> None:
    if not isinstance(table, Mapping):
        raise TypeError(f"table must be a mapping, got {type(table).__name__}")
    for key, entry in table.items():
        if not isinstance(entry, ColumnTypeEntry):
            raise TypeError(
                f"table[{key!r}] must be a ColumnTypeEntry, got {type(entry).__name__}"
            )


def _outer_from_table(table, request, value_cls, property_reports=()):
    """Create the outer answer from a full table and the request that narrowed it."""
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


class _ColumnTypeAnswer:
    """Lookup and construction shared by both column-type answers."""

    table: Mapping[Any, ColumnTypeEntry]

    def verdict(self, item: Any) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one key; absent when unlisted."""
        entry = self.table.get(item)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)

    @classmethod
    def from_table(
        cls,
        table: Mapping[Any, ColumnTypeEntry],
        request: Optional[PythonTypeRequest] = None,
        property_reports: Tuple[SuggestionPropertyReport, ...] = (),
    ):
        """Create the outer answer from a full table and the request that narrowed it."""
        return _outer_from_table(
            table, request or PythonTypeRequest(), cls, property_reports
        )


@dataclass(frozen=True)
class ColumnTypeSuggestion(_ColumnTypeAnswer):
    """The column class suggested for each framework-modelled Python type.

    ``table`` is copied on construction so a caller owns what it was handed.
    ``verdict`` keeps the historical lookup for one key.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[Any, ColumnTypeEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        check_answer_shape(
            self.status,
            self.state,
            bool(self.table),
            self.alternatives,
            self.reason,
        )


@dataclass(frozen=True)
class SpecificColumnTypeSuggestion(_ColumnTypeAnswer):
    """Column classes for this backend's own value types."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[Any, ColumnTypeEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        check_answer_shape(
            self.status,
            self.state,
            bool(self.table),
            self.alternatives,
            self.reason,
        )


__all__ = [
    "ColumnTypeEntry",
    "ColumnTypeRequest",
    "ColumnTypeSuggestion",
    "SpecificColumnTypeRequest",
    "SpecificColumnTypeSuggestion",
]
