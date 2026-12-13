# src/rhosocial/activerecord/backend/suggestion/definitions/batch_limits.py
"""How many rows one statement may carry on this backend.

A backend answers with what its engine **and driver** allow; ``None`` means the
backend has no static limit for that dimension (for example MySQL's packet
size, which is a runtime setting). The framework never invents a number: it
sends the caller's ``batch_size`` when given, and otherwise caps the batch at
the smallest declared limit. A declared ceiling must be one a statement can
actually be sent with, not merely the server's documented maximum.

``max_sql_length`` is the one dimension a backend can only answer as a
documented constant: the expression layer never renders SQL, so the length of
the statement is known at execution time and nowhere earlier. It is counted in
characters, not bytes -- the encoded byte count belongs to the driver and the
network, which no static answer can see.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class BatchLimitsSuggestion:
    """The batch dimensions a backend can state statically.

    ``max_rows``
        The largest number of rows one statement may carry.
    ``max_parameters``
        The largest number of bound parameters one statement may safely carry
        through the driver this framework uses. It may be smaller than the
        server's documented limit: the driver can wrap a statement in its own
        request and count its bookkeeping arguments against the same budget.
    ``max_sql_length``
        The largest rendered SQL text one statement may carry, in characters.
        ``None`` means no static length is stateable (a runtime packet setting,
        a deployment-dependent limit). Unlike the two count dimensions, a
        declared ``0`` is meaningless -- a statement with no text is not a
        statement -- and is refused.
    ``default_rows``
        The batch size to use when the caller names none, when that is smaller
        than what the hard limits permit. ``None`` leaves the caller's own
        default in place.
    """

    max_rows: Optional[int] = None
    max_parameters: Optional[int] = None
    max_sql_length: Optional[int] = None
    default_rows: Optional[int] = None

    def __post_init__(self) -> None:
        """A declared length must be a length; the count dims keep their ``0``."""
        if self.max_sql_length is not None and self.max_sql_length <= 0:
            raise ValueError("max_sql_length must be positive when declared")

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


__all__ = ["BatchLimitsSuggestion"]
