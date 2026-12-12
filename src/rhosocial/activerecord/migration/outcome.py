# src/rhosocial/activerecord/migration/outcome.py
"""Frozen, dialect-neutral outcomes for user-facing change planning.

The lower layers deliberately expose pieces: :func:`plan_changes` emits
single-action expressions plus frozen suggestion points, and
:func:`resolve_suggestions` returns a tri-state report. This module composes
them into a single value a migration can inspect and hand to
``ctx.apply_change()``. Nothing here renders SQL or constructs an expression:
the chains are exactly the ones a dialect returned through ``\\mathcal{I}``.

Both outcomes keep every non-applicable point visible. For model-declaration
changes a backend's ``False`` (explicitly unsupported), ``None`` (no answer)
and a missing protocol stay different. A partition-maintenance point is
different again: whether the point exists (``implemented``), whether it can be
addressed (``applicable``), and what the backend answered are three separate
facts, so a planner can explain *why* nothing is applied instead of silently
dropping it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Tuple

from ..backend.dialect.partition_capability import PartitionCapability
from ..backend.suggestion.definitions import (
    PartitionOperation,
    SuggestionAnswerStatus,
)
from .schema_change import ResolvedSuggestion  # noqa: F401  (compatibility export)


@dataclass(frozen=True)
class SchemaChangeOutcome:
    """Result of planning a model-declaration schema change.

    ``statements`` is the executable chain: one core expression per statement,
    already materialised by ``plan_changes`` from the backend's ALTER suggestion.
    ``unresolved`` holds every step or whole-request refusal the plan could not
    turn into a statement, so nothing is silently dropped. ``is_complete``
    answers whether the chain may run as a whole.
    """

    statements: Tuple[Any, ...] = ()
    unresolved: Tuple[Any, ...] = ()

    @property
    def is_complete(self) -> bool:
        """True when no planned step was left without an executable statement."""
        return not self.unresolved

    def report(self) -> str:
        """A text description of what can be applied and what cannot, and why.

        Deliberately SQL-free: it names statement counts, plan labels and
        protocol names, never rendered SQL.
        """
        lines = [
            f"Schema change plan: {len(self.statements)} executable statement(s).",
        ]
        for entry in self.unresolved:
            label = getattr(entry, "label", "alter_table")
            reason = getattr(entry, "reason", "") or "the backend did not resolve it"
            protocol = getattr(entry, "protocol", "suggest_alter_table")
            lines.append(f"  unsupported: {label} — {reason} ({protocol}).")
        return "\n".join(lines)


@dataclass(frozen=True)
class PartitionChangeOutcome:
    """Result of planning one partition-maintenance operation.

    ``capability`` is read from the dialect **before** any suggestion is asked.
    When it is ``AUTOMATIC`` or ``UNSUPPORTED`` there is nothing addressable by
    name, so ``applicable`` is ``False`` and no backend suggestion is
    consulted. When it is ``NATIVE`` but the dialect does not implement
    the operation's own protocol, ``implemented`` is ``False``.
    Neither case is an ``absent`` value: the decision point is structurally
    skipped.

    When both flags are true, ``answer`` is the backend's value unchanged; its
    ``status`` (``satisfied``/``refused``) and ``state``
    (``valued``/``absorbed``/``absent``) are exposed by the properties below.
    """

    capability: PartitionCapability
    operation: PartitionOperation
    applicable: bool
    implemented: bool
    answer: Optional[Any] = None

    @property
    def status(self) -> str:
        """``not-applicable`` / ``not-implemented`` / ``satisfied`` / ``refused``."""
        if not self.applicable:
            return "not-applicable"
        if not self.implemented or self.answer is None:
            return "not-implemented"
        return self.answer.status.value

    @property
    def state(self) -> Optional[str]:
        """The value state, or ``None`` when the point was structurally skipped."""
        return self.answer.state.value if self.answer is not None else None

    @property
    def operations(self) -> Tuple[Any, ...]:
        """The suggested expression chain; empty unless the answer is valued."""
        return self.answer.operations if self.answer is not None else ()

    @property
    def alternatives(self) -> Tuple[Any, ...]:
        """The fallback mechanisms named by a refusal."""
        return self.answer.alternatives if self.answer is not None else ()

    @property
    def reason(self) -> str:
        """An operator-facing explanation, SQL-free."""
        if self.answer is not None:
            return self.answer.reason
        if not self.applicable:
            if self.capability is PartitionCapability.AUTOMATIC:
                return (
                    "the engine manages partitioning itself; "
                    "there is no partition DDL to target"
                )
            return "the backend has no table partitioning"
        return "the backend does not implement the partition-maintenance suggestion protocol"

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.answer is not None and self.answer.is_actionable

    @property
    def is_complete(self) -> bool:
        """True when the intent was answered with a satisfied suggestion."""
        return (
            self.applicable
            and self.implemented
            and self.answer is not None
            and self.answer.status is SuggestionAnswerStatus.SATISFIED
        )

    def report(self) -> str:
        """A text description of capability, status and applicability."""
        if self.is_actionable:
            detail = f"{len(self.operations)} operation(s) ready to apply."
        elif self.is_complete:
            detail = f"nothing to apply; {self.reason or 'no action needed'}."
        elif self.answer is not None:
            detail = f"{self.status}; {self.reason or 'no reason given'}."
        else:
            detail = f"{self.status}; {self.reason}."
        return (
            f"Partition change '{self.operation}': capability={self.capability}, "
            f"status={self.status}, state={self.state}; {detail}"
        )


__all__ = ["SchemaChangeOutcome", "PartitionChangeOutcome"]
