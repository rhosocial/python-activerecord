# src/rhosocial/activerecord/backend/base/statement_scale.py
"""The statement-scale advisory, at the execution boundary and nowhere else.

Why here and not earlier: the expression dialect system never formats SQL, so
the length of a statement is unknowable while expressions are being created. The
parameter count is knowable earlier, but the two dimensions answer one question
-- how big is the statement about to be -- and splitting them across two layers
would mean the count is checked where the length cannot be. So both are checked
here, at the boundary every execution passes through, and neither is checked
earlier.

What it does and does not do: it warns when the statement exceeds a scale the
backend declared (parameter count, formatted length in characters) and lets the
statement run. It never refuses -- an oversized statement may be exactly what
the caller meant -- and never rewrites or splits anything; the batch sizing in
``base/bulk_operations`` and ``base/batch_execution`` is the shaping layer,
this is the backstop for the shapes it does not see (a statement assembled by hand, a
literal IN list carrying no parameters at all).

Structurally absent is silent: a backend without the batch-limits protocol, or
one that answers ``None`` for a dimension (a runtime packet setting, a
deployment-dependent limit), raises nothing -- the framework never invents a
number to warn against.
"""

from __future__ import annotations

import warnings
from typing import Any

from ..suggestion.definitions import BatchLimitsRequest
from ..suggestion.protocols import BatchLimitsSuggestionSupport
from ..warnings import StatementScaleWarning


def warn_statement_scale(backend: Any, sql: str, parameter_count: int) -> None:
    """Warn when the statement about to run exceeds a declared scale.

    ``sql`` is the formatted text and ``parameter_count`` the number of bound
    values one execution of it carries -- the two facts this advisory knows at
    the execution boundary. An undeclared dimension never warns.
    """
    dialect = getattr(backend, "dialect", None)
    if dialect is None:
        return
    if not isinstance(dialect, BatchLimitsSuggestionSupport):
        return
    # The operation is not known at this boundary; the formatted length is.
    answer = dialect.suggest_batch_limits(BatchLimitsRequest(sql_length=len(sql)))

    offences = []
    if answer.max_parameters is not None and parameter_count > answer.max_parameters:
        offences.append(
            f"{parameter_count} bound parameter(s) against the declared "
            f"ceiling of {answer.max_parameters}"
        )
    if answer.max_sql_length is not None and len(sql) > answer.max_sql_length:
        offences.append(
            f"{len(sql)} character(s) of rendered SQL against the declared "
            f"ceiling of {answer.max_sql_length}"
        )
    if not offences:
        return

    warnings.warn(
        StatementScaleWarning(
            "the statement to execute exceeds a scale this backend declares: "
            + "; ".join(offences)
            + ". The statement runs as given: this is advice, not a refusal."
        ),
        stacklevel=2,
    )


__all__ = ["warn_statement_scale"]
