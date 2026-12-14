# src/rhosocial/activerecord/backend/suggestion/definitions/explain_format_suggestion.py
"""Value definitions for the EXPLAIN-format suggestion.

One decision point: *which EXPLAIN output format should this dialect use for
this query?* The request carries facts only -- the query kind, whether the plan
is estimated or executed, the tables involved, the caller's preference and what
the caller asked to be reported. The dialect reads its own version and
capability switches; version, connection and SQL text never enter the request.

The answer keeps status and value apart: ``status`` says whether the point was
answered or refused, ``state`` says what the answer carries. A refusal is an
absent value that names alternatives, never a format the formatter later drops.
A backend with no decision point at all is a structural skip in
``ExplainFormatResolution`` -- not an absent value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from ...expression.statements.explain import ExplainFormat
from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState


class ExplainQueryKind(str, Enum):
    """What kind of statement the plan is for."""

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    SELECT = "select"
    DML = "dml"  # INSERT / UPDATE / DELETE / MERGE
    DDL = "ddl"


class ExplainPlanMode(str, Enum):
    """Whether the plan is estimated or actually executed."""

    __str__ = str.__str__

    ESTIMATED = "estimated"
    ACTUAL = "actual"


class ExplainProperty(str, Enum):
    """A property the caller may ask the suggestion to report on.

    A report's ``name`` is the member's value (``"format"``, ``"analyze"``,
    ``"actual_plan"``, ``"partition_pruning"``), so the vocabulary is shared
    rather than spelled privately by each backend.
    """

    __str__ = str.__str__

    FORMAT = "format"
    ANALYZE = "analyze"
    ACTUAL_PLAN = "actual_plan"
    PARTITION_PRUNING = "partition_pruning"


@dataclass(frozen=True)
class ExplainTableFact:
    """One table the planned statement reads.

    ``tables`` currently never changes the format choice; it exists so a
    property report (``PARTITION_PRUNING``) has the facts it needs without a
    second request shape.
    """

    name: str
    partitioned: bool = False
    partition_count: Optional[int] = None


@dataclass(frozen=True)
class ExplainFormatRequest:
    """The facts every dialect can be asked the same question with."""

    query_kind: ExplainQueryKind = ExplainQueryKind.SELECT
    analyze: bool = False
    plan_mode: ExplainPlanMode = ExplainPlanMode.ESTIMATED
    tables: Tuple[ExplainTableFact, ...] = ()
    preferred: Optional[ExplainFormat] = None
    strict: bool = False
    requested: Tuple[ExplainProperty, ...] = ()

    def __post_init__(self) -> None:
        """Reject a request that contradicts itself.

        ``analyze`` and ``plan_mode=ACTUAL`` are one fact stated twice; the
        other direction is the same rule: an actual plan is an executed plan.
        """
        if (self.plan_mode is ExplainPlanMode.ACTUAL) != self.analyze:
            raise ValueError(
                "plan_mode=ACTUAL and analyze=True are one fact: "
                f"got analyze={self.analyze!r}, plan_mode={self.plan_mode!r}"
            )


@dataclass(frozen=True)
class ExplainFormatSuggestion:
    """The answer: a chosen format, the dialect's default spelling, or a refusal.

    Invariants, enforced here so no backend can express a half-answer:

    * ``valued`` <=> ``format`` is named, and a named format is ``satisfied``;
    * a ``satisfied``/``valued`` answer carries no alternatives;
    * ``refused`` is ``absent``, names no format, and names its alternatives;
    * the chosen format is never repeated among its alternatives;
    * the format vocabulary is closed: only ``ExplainFormat`` members.

    Whether an alternative is actually supported is a dialect question, so
    the shared contract checks it; this value cannot see a dialect.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    format: Optional[ExplainFormat] = None
    alternatives: Tuple[ExplainFormat, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.format is not None and not isinstance(self.format, ExplainFormat):
            raise ValueError(f"format must be an ExplainFormat member or None, got {self.format!r}")
        for alternative in self.alternatives:
            if not isinstance(alternative, ExplainFormat):
                raise ValueError(
                    "alternatives must be ExplainFormat members, " f"got {alternative!r}"
                )
        valued = self.state is SuggestionValueState.VALUED
        if valued != (self.format is not None):
            raise ValueError(
                "a valued answer names a format and a named format is valued: "
                f"got state={self.state!r}, format={self.format!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.format is not None:
                raise ValueError("a refusal names no format")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
        if self.format is not None and self.format in self.alternatives:
            raise ValueError("the chosen format is not one of its own alternatives")


@dataclass(frozen=True)
class ExplainFormatResolution:
    """Whether the dialect has the EXPLAIN-format decision point, and its answer.

    This is the only place a structural skip is expressed: ``implemented=False``
    means "this backend has no such decision point" and carries no answer. It
    is never spelled as an ``absent`` suggestion value.
    """

    implemented: bool
    answer: Optional[ExplainFormatSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "ExplainFormat",
    "ExplainFormatRequest",
    "ExplainFormatResolution",
    "ExplainFormatSuggestion",
    "ExplainPlanMode",
    "ExplainProperty",
    "ExplainQueryKind",
    "ExplainTableFact",
]
