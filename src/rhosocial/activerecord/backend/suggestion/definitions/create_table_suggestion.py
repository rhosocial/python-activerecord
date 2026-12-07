# src/rhosocial/activerecord/backend/suggestion/definitions/create_table_suggestion.py
"""CreateTableSuggestion -- how this backend spells CREATE TABLE.

``inline`` says whether the whole declaration (fields, constraints, indexes,
partitioning) fits in one statement; ``transactional_ddl`` says whether the
backend runs DDL inside a transaction; ``statements`` is the chain to execute in
order. Subpartitioning is part of this answer on backends that spell it
(MySQL/Oracle ``SUBPARTITION BY``), not a separate operation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


@dataclass(frozen=True)
class CreateTableSuggestion:
    """The statement chain for a CREATE TABLE declaration."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    statements: Tuple["BaseExpression", ...] = ()
    inline: bool = False
    transactional_ddl: bool = False
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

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

        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused suggestion must be absent")
        if self.state is SuggestionValueState.VALUED and not statements:
            raise ValueError("a valued suggestion must carry at least one statement")
        if self.state is not SuggestionValueState.VALUED and statements:
            raise ValueError(
                f"a {self.state.value} suggestion must not carry statements"
            )

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete statement chain to apply."""
        return self.state is SuggestionValueState.VALUED

    def statements_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the statement chain, or ``None`` for every non-valued state."""
        return self.statements if self.is_actionable else None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


__all__ = ["CreateTableSuggestion"]
