# src/rhosocial/activerecord/backend/base/partition_pruning.py
"""The partition-pruning advisory, shared by the query and DML paths.

Efficiency advice (rule S15): the backend answers whether the partition layout
will be used, and this module turns that answer into caller-layer behaviour --
a warning when the answer is ``not-used`` and the caller holds nothing that
would change it, silence otherwise. It never refuses and never rewrites.

One implementation for DQL and DML, because the facts are the same either way:
the model names the partition key, the WHERE tree says what it constrains, and
the dialect answers for its engine's rules. A second copy of that comparison
would be a second place for it to drift.

Structurally absent is a first-class outcome: a backend that does not implement
the protocol keeps the engine-neutral advisory the query layer has always had
(``None`` is returned so the caller falls back), and a mode of ``UNSUPPORTED``
means there is no partitioning to advise about in the first place.
"""

from __future__ import annotations

import warnings
from types import MappingProxyType
from typing import Any, Optional, Tuple

from ..dialect.partition_capability import (
    PartitionCapability,
    resolve_partition_capability,
)
from ..expression.bases import iter_constrained_columns, referenced_columns
from ..suggestion.definitions import (
    ConstraintKind,
    PartitionPruningRequest,
    PartitionPruningSuggestion,
    PartitionStrategy,
    PruningVerdict,
)
from ..warnings import PartitionPruningWarning

#: The neutral shape words the expression walk reports, mapped onto the
#: suggestion vocabulary this module owns. A shape the walk does not name is
#: ``OTHER``: honest about being unread, not a guess about being unusable.
_SHAPES = {"equality": ConstraintKind.EQUALITY, "range": ConstraintKind.RANGE}


def advise_partition_pruning(
    model: Any, where: Any, backend: Any
) -> Optional[PartitionPruningSuggestion]:
    """Warn when the operation will not use the table's partitioning.

    Returns the answer that drove the behaviour, or ``None`` when no answer was
    reachable -- no partitioning declared, no dialect to ask, a mode of
    ``UNSUPPORTED``, or a structurally absent protocol. The caller treats
    ``None`` as "keep the engine-neutral behaviour you had".
    """
    key_columns = tuple(getattr(model, "partition_key_columns", lambda: ())())
    if not key_columns:
        return None
    dialect = getattr(backend, "dialect", None)
    if dialect is None:
        return None
    if resolve_partition_capability(dialect) is PartitionCapability.UNSUPPORTED:
        return None
    protocol = getattr(dialect, "suggest_partition_pruning", None)
    if not callable(protocol):
        return None
    answer = protocol(_pruning_request(model, where, key_columns))
    if answer.verdict is PruningVerdict.NOT_USED:
        warnings.warn(
            PartitionPruningWarning(_message(model, key_columns, answer)),
            stacklevel=2,
        )
    return answer


def advise_from_options(
    backend: Any, log_context: Any, where: Any
) -> Optional[PartitionPruningSuggestion]:
    """The DML entry point: the model travels in the execution's log context.

    Returns ``None`` when the context carries no model class (a raw expression
    statement knows no partition declaration, so there is nothing to advise).
    """
    model = getattr(log_context, "model", None)
    if model is None or not hasattr(model, "partition_key_columns"):
        return None
    return advise_partition_pruning(model, where, backend)


def _pruning_request(
    model: Any, where: Any, key_columns: Tuple[str, ...]
) -> PartitionPruningRequest:
    """Build the request from declaration facts; no value ever travels."""
    referenced = referenced_columns(where)
    constrained = tuple(name for name in key_columns if name in referenced)
    shapes = {name: shape for name, shape in iter_constrained_columns(where) if name in key_columns}
    kinds = {name: _SHAPES.get(shapes.get(name), ConstraintKind.OTHER) for name in constrained}
    clauses = _declared_clauses(model)
    return PartitionPruningRequest(
        key_columns=key_columns,
        strategy=_declared_strategy(clauses),
        subpartition=len(clauses) > 1,
        constrained=constrained,
        constraint_kinds=MappingProxyType(kinds),
        required_filter=_declares_required_filter(model),
    )


def _declared_clauses(model: Any) -> Tuple[Any, ...]:
    """The model's partition declaration, as a tuple of clause nodes."""
    declaration = model.table_partition()
    if declaration is None:
        return ()
    if isinstance(declaration, (list, tuple)):
        return tuple(declaration)
    return (declaration,)


def _declared_strategy(clauses: Tuple[Any, ...]) -> Optional[PartitionStrategy]:
    """The first clause's strategy word, when the vocabulary names it."""
    if not clauses:
        return None
    method = getattr(clauses[0], "method", None)
    if not isinstance(method, str):
        return None
    try:
        return PartitionStrategy(method.strip().upper())
    except ValueError:
        return None


def _declares_required_filter(model: Any) -> bool:
    """Whether the declared table options make the engine refuse unfiltered reads.

    Recognised by name (a partition-filter option says so), never by position:
    a backend whose option node is named otherwise reports ``False`` and the
    advice stays silent about a gate it cannot see.
    """
    options = model.table_options()
    if not options:
        return False
    declared = options if isinstance(options, (list, tuple)) else (options,)
    for option in declared:
        text = type(option).__name__
        for value in vars(option).values() if hasattr(option, "__dict__") else ():
            if isinstance(value, str):
                text = f"{text} {value}"
        if "partition_filter" in text.lower():
            return True
    return False


def _message(model: Any, key_columns: Tuple[str, ...], answer: PartitionPruningSuggestion) -> str:
    """Name the table, name the columns, name the action that would prune."""
    actions = ", ".join(str(alternative) for alternative in answer.alternatives) or answer.reason
    return (
        f"query on {model.table_name()} constrains none of its partition key "
        f"column(s) {', '.join(key_columns)}: it reads every partition instead "
        f"of the one(s) those columns select ({actions}). Add the column(s) to "
        f"the query if that is not the intent."
    )


__all__ = [
    "advise_partition_pruning",
    "advise_from_options",
]
