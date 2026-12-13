# src/rhosocial/activerecord/backend/suggestion/definitions/create_table_suggestion.py
"""CreateTableSuggestion -- how this backend spells CREATE TABLE.

``inline`` says whether the whole declaration (fields, constraints, indexes,
partitioning) fits in one statement; when an ordered plan is supplied it is
the stronger claim that the plan is exactly one ``TABLE`` step. ``steps`` is
that ordered plan (generated-key object, table, partition children, indexes,
comments, constraints with foreign keys last). ``transactional_ddl`` says
whether the backend runs DDL inside a transaction -- it is advisory: a
``False`` answer adds :class:`TableAdvisory` warnings, never a refusal.
``advisories`` carries them, and ``failure_policy`` says what a runner may
promise when a step fails. ``statements`` remains the flat chain for callers
that only need the executable list.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState
from .table_plan import (
    CreateTableFallback,
    FailurePolicy,
    TableAdvisory,
    TableStep,
    TableStepRole,
    normalise_alternatives,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


@dataclass(frozen=True)
class CreateTableSuggestion:
    """The statement chain and ordered plan for a CREATE TABLE declaration."""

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
    #: The layout answer the plan was built from, when one was asked.
    layout: Optional[Any] = None
    #: The generated-key answer the plan was built from, when one was asked.
    generated_key: Optional[Any] = None
    #: The partition build answer, when a partition was declared.
    partition: Any = None

    def __post_init__(self) -> None:
        """Normalise the closed vocabularies and enforce the value invariants."""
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
            normalise_alternatives(self.alternatives, CreateTableFallback),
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
            raise ValueError(
                f"a {self.state.value} suggestion must not carry statements"
            )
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


__all__ = ["CreateTableSuggestion"]
