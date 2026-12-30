# src/rhosocial/activerecord/backend/suggestion/definitions/batch_limits.py
"""How many rows one statement may carry on this backend.

A backend answers with what its engine **and driver** allow; ``None`` means the
backend has no static limit for that dimension (for example MySQL's packet
size, which is a runtime setting). The framework never invents a number: it
sends the caller's ``batch_size`` when given, and otherwise caps the batch at
the smallest declared limit. A declared ceiling must be one a statement can
actually be sent with, not merely the server's documented maximum.

``max_sql_length`` is the one dimension a backend can only answer as a
documented constant: the expression layer never formats SQL, so the length of
the statement is known at execution time and nowhere earlier. It is counted in
characters, not bytes -- the encoded byte count belongs to the driver and the
network, which no static answer can see.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState


class BatchOperationKind(str, Enum):
    """The kind of statement a batch limit applies to."""

    __str__ = str.__str__

    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"
    SELECT_IN = "select_in"


class BatchLimitProperty(str, Enum):
    """A limit dimension the caller may ask to be reported."""

    __str__ = str.__str__

    MAX_ROWS = "max_rows"
    MAX_PARAMETERS = "max_parameters"
    MAX_SQL_LENGTH = "max_sql_length"
    DEFAULT_ROWS = "default_rows"
    ROWS_PER_STATEMENT = "rows_per_statement"


class BatchLimitStrategy(str, Enum):
    """What a refused batch can do instead."""

    __str__ = str.__str__

    SMALLER_BATCH = "smaller_batch"
    LITERAL_IN_LIST = "literal_in_list"
    SINGLE_STATEMENT = "single_statement"
    RAISE_PACKET_SETTING = "raise_packet_setting"
    MIGRATION = "migration"


@dataclass(frozen=True)
class BatchLimitsRequest:
    """The facts a batch-limit question is asked with.

    ``parameters_per_row`` is how many bound parameters one row contributes;
    ``row_count`` and ``sql_length`` are the caller's planned statement size.
    A caller that has formatted nothing yet leaves the latter two ``None`` and
    only reads the static dimensions.
    """

    operation: BatchOperationKind = BatchOperationKind.INSERT
    parameters_per_row: int = 0
    row_count: Optional[int] = None
    sql_length: Optional[int] = None
    requested: Tuple[BatchLimitProperty, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.operation, BatchOperationKind):
            raise ValueError(f"operation must be a BatchOperationKind, got {self.operation!r}")
        if self.parameters_per_row < 0:
            raise ValueError("parameters_per_row cannot be negative")
        if self.row_count is not None and self.row_count < 0:
            raise ValueError("row_count cannot be negative")
        if self.sql_length is not None and self.sql_length <= 0:
            raise ValueError("sql_length must be positive when declared")
        requested = tuple(
            BatchLimitProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        if any(not isinstance(item, BatchLimitProperty) for item in requested):
            raise ValueError(f"requested must hold BatchLimitProperty members, got {requested!r}")
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class BatchLimitsSuggestion:
    """The batch dimensions a backend can state statically, and its verdict.

    ``max_rows``
        The largest number of rows one statement may carry.
    ``max_parameters``
        The largest number of bound parameters one statement may safely carry
        through the driver this framework uses. It may be smaller than the
        server's documented limit: the driver can wrap a statement in its own
        request and count its bookkeeping arguments against the same budget.
    ``max_sql_length``
        The largest formatted SQL text one statement may carry, in characters.
        ``None`` means no static length is stateable. A declared ``0`` is
        meaningless and refused.
    ``default_rows``
        The batch size to use when the caller names none, when that is smaller
        than what the hard limits permit.
    ``rows_per_statement``
        The row count the answer recommends for the request's planned
        statement, when the request supplied ``row_count``.
    """

    status: SuggestionAnswerStatus = SuggestionAnswerStatus.SATISFIED
    state: SuggestionValueState = None  # derived when omitted
    max_rows: Optional[int] = None
    max_parameters: Optional[int] = None
    max_sql_length: Optional[int] = None
    default_rows: Optional[int] = None
    rows_per_statement: Optional[int] = None
    alternatives: Tuple[BatchLimitStrategy, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if self.state is None:
            has_dimension = any(
                item is not None
                for item in (
                    self.max_rows,
                    self.max_parameters,
                    self.max_sql_length,
                    self.default_rows,
                )
            )
            object.__setattr__(
                self,
                "state",
                SuggestionValueState.VALUED
                if has_dimension
                else SuggestionValueState.ABSENT,
            )
        for name, value in (
            ("max_rows", self.max_rows),
            ("max_parameters", self.max_parameters),
            ("default_rows", self.default_rows),
        ):
            if value is not None and value < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.rows_per_statement is not None and self.rows_per_statement < 0:
            raise ValueError("rows_per_statement cannot be negative")
        if self.max_sql_length is not None and self.max_sql_length <= 0:
            raise ValueError("max_sql_length must be positive when declared")
        for alternative in self.alternatives:
            if not isinstance(alternative, BatchLimitStrategy):
                raise ValueError(
                    f"alternatives must be BatchLimitStrategy members, got {alternative!r}"
                )
        dimensions = (
            self.max_rows,
            self.max_parameters,
            self.max_sql_length,
            self.default_rows,
        )
        valued = self.state is SuggestionValueState.VALUED
        if valued != any(item is not None for item in dimensions):
            raise ValueError(
                "a valued answer declares at least one limit; an answer with no "
                "limit is absent"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if any(item is not None for item in dimensions) or self.rows_per_statement is not None:
                raise ValueError("a refusal declares no limit")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")

    def rows_per_batch(self, parameters_per_row: int) -> Optional[int]:
        """The largest safe row count for one statement, or ``None`` for no limit.

        ``parameters_per_row`` is how many bound parameters one row contributes;
        a caller that binds none passes ``0`` and only the row limits apply. A
        ``0`` answer means a single row already exceeds the parameter budget --
        the caller must refuse rather than send a statement that cannot fit.
        """
        candidates = []
        if self.max_rows is not None:
            candidates.append(self.max_rows)
        if self.max_parameters is not None and parameters_per_row > 0:
            candidates.append(self.max_parameters // parameters_per_row)
        if self.default_rows is not None:
            candidates.append(self.default_rows)
        return min(candidates) if candidates else None

    def default_batch_size(self, fallback: int) -> int:
        """The size to use when the caller names none, capped by the row limit."""
        base = self.default_rows or fallback
        if self.max_rows is not None:
            return min(base, self.max_rows)
        return base


@dataclass(frozen=True)
class BatchLimitsResolution:
    """Whether the dialect has the batch-limit decision point, and its answer."""

    implemented: bool
    answer: Optional[BatchLimitsSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "BatchLimitProperty",
    "BatchLimitStrategy",
    "BatchLimitsRequest",
    "BatchLimitsResolution",
    "BatchLimitsSuggestion",
    "BatchOperationKind",
]
