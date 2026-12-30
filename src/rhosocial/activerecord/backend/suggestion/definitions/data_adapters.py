# src/rhosocial/activerecord/backend/suggestion/definitions/data_adapters.py
"""Request, entry and value definitions for the data-adapter suggestions.

The adapter table is sparse by nature: a key absent from it means the driver
binds that Python value natively. A present key may still refuse -- there is a
value that needs adapting but no adapter -- and that refusal is an explicit
entry, never the same absence as native pass-through.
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
    from ...type_adapter import SQLTypeAdapter


@dataclass(frozen=True)
class DataAdapterRequest(PythonTypeRequest):
    """Ask the adapter table, optionally for one Python type."""

    PROPERTIES = (
        TypeSuggestionProperty.FRESHNESS,
        TypeSuggestionProperty.ROUND_TRIP,
    )


@dataclass(frozen=True)
class SpecificDataAdapterRequest(PythonTypeRequest):
    """Ask the backend-owned adapter table, optionally for one type."""

    PROPERTIES = (
        TypeSuggestionProperty.FRESHNESS,
        TypeSuggestionProperty.ROUND_TRIP,
    )


@dataclass(frozen=True)
class DataAdapterEntry:
    """One key's answer in an adapter table."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    value: Optional[Tuple["SQLTypeAdapter", Type]] = None
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        if self.value is not None:
            if not isinstance(self.value, tuple) or len(self.value) != 2:
                raise TypeError(
                    f"value must be an (adapter, driver type) pair, got {self.value!r}"
                )
            if not isinstance(self.value[1], type):
                raise TypeError(
                    f"the driver target must be a type, got {self.value[1]!r}"
                )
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
    def valued(cls, adapter: "SQLTypeAdapter", driver_type: Type) -> "DataAdapterEntry":
        """An entry that carries an adapter and its driver target."""
        return cls(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            value=(adapter, driver_type),
        )

    @classmethod
    def absent(cls) -> "DataAdapterEntry":
        """An entry with a decision point but no adapter."""
        return cls(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)

    @classmethod
    def refused(
        cls, alternatives: Tuple[TypeFallback, ...], reason: str
    ) -> "DataAdapterEntry":
        """An entry that names what to try instead and why."""
        return cls(
            SuggestionAnswerStatus.REFUSED,
            SuggestionValueState.ABSENT,
            alternatives=alternatives,
            reason=reason,
        )


def _check_table(table: Mapping[Any, DataAdapterEntry]) -> None:
    if not isinstance(table, Mapping):
        raise TypeError(f"table must be a mapping, got {type(table).__name__}")
    for key, entry in table.items():
        if not isinstance(entry, DataAdapterEntry):
            raise TypeError(
                f"table[{key!r}] must be a DataAdapterEntry, got {type(entry).__name__}"
            )


@dataclass(frozen=True)
class DataAdapterSuggestion:
    """Suggested ``(adapter, driver type)`` per Python type needing conversion."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[Type, DataAdapterEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        check_answer_shape(
            self.status, self.state, bool(self.table), self.alternatives, self.reason
        )

    def verdict(self, item: Type) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one type; absent means pass-through."""
        entry = self.table.get(item)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)


@dataclass(frozen=True)
class SpecificDataAdapterSuggestion:
    """Adapter suggestions for this backend's own value types."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    table: Mapping[Type, DataAdapterEntry]
    alternatives: Tuple[TypeFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _check_table(self.table)
        object.__setattr__(self, "table", dict(self.table))
        check_answer_shape(
            self.status, self.state, bool(self.table), self.alternatives, self.reason
        )

    def verdict(self, item: Type) -> Tuple[SuggestionAnswerStatus, SuggestionValueState]:
        """The entry's status/state pair for one type; absent when unlisted."""
        entry = self.table.get(item)
        if entry is None:
            return (SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT)
        return (entry.status, entry.state)


def data_adapter_answer(
    table: Mapping[Type, DataAdapterEntry],
    request: PythonTypeRequest,
    value_cls: type = DataAdapterSuggestion,
    property_reports: Tuple[SuggestionPropertyReport, ...] = (),
):
    """Create an outer adapter answer from a table and the request that narrowed it."""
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


__all__ = [
    "DataAdapterEntry",
    "DataAdapterRequest",
    "DataAdapterSuggestion",
    "SpecificDataAdapterRequest",
    "SpecificDataAdapterSuggestion",
    "data_adapter_answer",
]
