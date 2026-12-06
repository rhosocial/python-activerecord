# src/rhosocial/activerecord/partition_advisory.py
"""The caller-side half of the partition-pruning advisory.

The backend answers whether an operation will use the table's partitioning;
what that answer is worth *saying* is decided here, in the layer that knows
which operation is running and which table it runs against. One message and one
emission point serve every path that can ask -- reads, writes, bulk writes and
the CLI's filter-time notice -- so the wording cannot drift between them.

Nothing here refuses and nothing here rewrites: a ``not-used`` verdict warns and
the operation still runs, unoptimized. That is the whole of rule S15. The other
two verdicts are silent, and the answer is handed back either way so a caller
that wants to act on it can.
"""

from __future__ import annotations

import warnings
from typing import Any, Optional

from rhosocial.activerecord.backend.base.partition_pruning import advise_partition_pruning
from rhosocial.activerecord.backend.suggestion.definitions import PruningVerdict
from rhosocial.activerecord.backend.warnings import PartitionPruningWarning

__all__ = [
    "advise",
    "warn_if_not_used",
    "warn_write",
]


def advise(model: Any, where: Any, backend: Any) -> Optional[Any]:
    """Build the declaration half, ask the backend, return the answer.

    ``None`` means no answer was reachable -- no partitioning declared, no
    dialect to ask, a structurally absent protocol -- and the caller keeps the
    engine-neutral behaviour it had before the suggestion existed.
    """
    return advise_partition_pruning(backend, model.partition_request(), where)


def warn_write(model: Any, options: Any, backend: Any) -> Optional[Any]:
    """The write path's entry: the conditions travel on the write options.

    Named because writes ask the same question reads do -- the partition
    layout does not care which direction the statement goes -- and because
    the options object is where a write's conditions already live, so no
    caller has to reach into it for the WHERE tree.
    """
    return warn_if_not_used(model, getattr(options, "where", None), backend)


def warn_if_not_used(model: Any, where: Any, backend: Any) -> Optional[Any]:
    """Ask, and word the one warning a not-used verdict earns.

    The message names the table, names the partition key columns, and names the
    route that would prune -- the alternatives the backend offered, or its
    reason when it offered none. It is a warning, never a refusal: the operation
    runs either way.
    """
    answer = advise(model, where, backend)
    if answer is None or answer.verdict is not PruningVerdict.NOT_USED:
        return answer
    request = model.partition_request()
    actions = ", ".join(str(alternative) for alternative in answer.alternatives)
    warnings.warn(
        PartitionPruningWarning(
            "query on {} constrains none of its partition key column(s) {}: "
            "it reads every partition instead of the one(s) those columns "
            "select ({}). Add the column(s) to the query if that is not the "
            "intent.".format(
                model.table_name(),
                ", ".join(request.key_columns),
                actions or answer.reason,
            )
        ),
        stacklevel=2,
    )
    return answer
