# src/rhosocial/activerecord/backend/suggestion/definitions/drop_table_suggestion.py
"""DropTableSuggestion -- how this backend spells DROP TABLE.

This is the delete-side counterpart of :class:`CreateTableSuggestion`.
``inline`` says whether the declaration is carried by the DROP TABLE
statement itself; when an ordered plan is supplied it means the plan is
exactly one ``TABLE`` step. ``steps`` is the reverse of the create order:
dependent constraints first, then the table, then sequences that outlive it.
``transactional_ddl`` is advisory -- a ``False`` answer adds
:class:`TableAdvisory` warnings, never a refusal. ``statements`` remains the
flat chain for callers that only need the executable list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .table_plan import (
    DropTableFallback,
    FailurePolicy,
    SequenceDisposition,
    TableAdvisory,
    TableStep,
    TableStepRole,
    normalise_alternatives,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


@dataclass(frozen=True)
class DropTableSuggestion:
    """The ordered plan and inline/transactional facts for DROP TABLE."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    statements: Tuple["BaseExpression", ...] = ()
    inline: bool = False
    transactional_ddl: bool = False
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()
    #: Ordered plan; an empty tuple means "no plan beyond the flat statements".
    steps: Tuple[TableStep, ...] = ()
    failure_policy: FailurePolicy = FailurePolicy.STOP_AND_REPORT
    #: Non-blocking warnings (a non-transactional chain still runs).
    advisories: Tuple[TableAdvisory, ...] = ()
    #: Routes to take instead of this answer, when one is refused or limited.
    alternatives: Tuple[Any, ...] = ()
    reason: str = ""
    #: Sequences the engine drops together with the table.
    owned_sequences: Tuple[str, ...] = ()
    #: Sequences that must be dropped by an explicit step after the table.
    external_sequences: Tuple[str, ...] = ()
    #: What happens to each named sequence: dropped with the table, kept, or
    #: owned outside this table.  The engine's answer, not the model's.
    sequence_dispositions: Tuple[Tuple[str, SequenceDisposition], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", SuggestionAnswerStatus(self.status))
        object.__setattr__(self, "state", SuggestionValueState(self.state))
        statements = self.statements
        if statements is None:
            statements = ()
        elif not isinstance(statements, (list, tuple)):
            statements = (statements,)
        else:
            statements = tuple(statements)
        object.__setattr__(self, "statements", statements)

        steps = self.steps
        if steps is None:
            steps = ()
        elif not isinstance(steps, (list, tuple)):
            steps = (steps,)
        else:
            steps = tuple(steps)
        object.__setattr__(self, "steps", steps)
        object.__setattr__(self, "failure_policy", FailurePolicy(self.failure_policy))
        object.__setattr__(
            self, "advisories", tuple(TableAdvisory(item) for item in self.advisories or ())
        )
        object.__setattr__(
            self,
            "alternatives",
            normalise_alternatives(self.alternatives, DropTableFallback),
        )
        object.__setattr__(
            self, "owned_sequences", tuple(self.owned_sequences or ())
        )
        object.__setattr__(
            self, "external_sequences", tuple(self.external_sequences or ())
        )
        object.__setattr__(
            self,
            "sequence_dispositions",
            tuple(
                (name, SequenceDisposition(state))
                for name, state in self.sequence_dispositions or ()
            ),
        )

        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused suggestion must be absent")
            if not self.alternatives:
                raise ValueError("a refused suggestion must name at least one alternative")
            if not self.reason:
                raise ValueError("a refused suggestion must explain the refusal")
        if self.state is SuggestionValueState.VALUED and not statements:
            raise ValueError("a valued suggestion must carry at least one statement")
        if self.state is not SuggestionValueState.VALUED and statements:
            raise ValueError(f"a {self.state.value} suggestion must not carry statements")
        if steps and self.inline:
            if len(steps) != 1 or steps[0].role is not TableStepRole.TABLE:
                raise ValueError(
                    "inline=True means the plan is exactly one TABLE step"
                )

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete statement chain to apply."""
        return self.state is SuggestionValueState.VALUED

    @property
    def step_roles(self) -> Tuple[TableStepRole, ...]:
        """The plan's roles, in execution order."""
        return tuple(step.role for step in self.steps)

    @property
    def step_statements(self) -> Tuple["BaseExpression", ...]:
        """The plan's materialised statements, in execution order."""
        return tuple(step.statement for step in self.steps if step.statement is not None)

    def statements_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the statement chain, or ``None`` for every non-valued state."""
        return self.statements if self.is_actionable else None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


__all__ = ["DropTableSuggestion"]
