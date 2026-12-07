# src/rhosocial/activerecord/backend/suggestion/definitions/partition_remove_partitioning_suggestion.py
"""PartitionRemovePartitioningSuggestion -- the value for one partition operation.

One operation, one value class. ``alternatives`` is a tuple of
``PartitionOperation`` members -- an enumeration the ActiveRecord layer can
decide on, not a free-text fallback. ``reason`` is deliberately absent: a refusal
is stated by ``status`` and ``state``, not explained in prose.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .partition import PartitionOperation

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


@dataclass(frozen=True)
class PartitionRemovePartitioningSuggestion:
    """The answer a dialect gives for this partition operation."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    operations: Tuple["BaseExpression", ...] = ()
    alternatives: Tuple[PartitionOperation, ...] = ()
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        """Normalise the closed vocabularies and enforce the value invariants."""
        object.__setattr__(self, "status", SuggestionAnswerStatus(self.status))
        object.__setattr__(self, "state", SuggestionValueState(self.state))
        object.__setattr__(
            self,
            "alternatives",
            tuple(PartitionOperation(item) for item in self.alternatives),
        )
        operations = self.operations
        if operations is None:
            operations = ()
        elif not isinstance(operations, (list, tuple)):
            operations = (operations,)
        else:
            operations = tuple(operations)
        object.__setattr__(self, "operations", operations)

        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused suggestion must be absent")
            if not self.alternatives:
                raise ValueError("a refused suggestion must name at least one alternative")
        if self.state is SuggestionValueState.VALUED and not operations:
            raise ValueError("a valued suggestion must carry at least one operation")
        if self.state is not SuggestionValueState.VALUED and operations:
            raise ValueError(
                f"a {self.state.value} suggestion must not carry operations"
            )

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.state is SuggestionValueState.VALUED

    def operations_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the expression chain, or ``None`` for every non-valued state."""
        return self.operations if self.is_actionable else None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


__all__ = ["PartitionRemovePartitioningSuggestion"]
