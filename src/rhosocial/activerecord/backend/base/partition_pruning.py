# src/rhosocial/activerecord/backend/base/partition_pruning.py
"""The partition-pruning advisory, shared by the query and DML paths.

Efficiency advice (rule S15): the backend answers whether the partition layout
will be used, and this module asks that question from the facts a caller can
state. It never refuses and never rewrites, and it never words anything either
-- the answer is handed back so the caller layer, which knows which operation
and which table it is running, decides what the answer is worth saying.

The request arrives carrying the declaration half (built by the model layer, in
the contract's own shape) and leaves carrying the statement half too: the
condition facts come from walking the WHERE tree, which is expression-layer
knowledge and belongs here. One implementation for DQL and DML, because the
facts are the same either way; a second copy of that comparison would be a
second place for it to drift.

Structurally absent is a first-class outcome: a backend that does not implement
the protocol keeps the engine-neutral advisory the query layer has always had
(``None`` is returned so the caller falls back), and a mode of ``UNSUPPORTED``
means there is no partitioning to advise about in the first place.

Nothing in this module knows that the model layer exists. The caller passes a
request value, not an object that can be asked things.
"""

from __future__ import annotations

import dataclasses
import warnings
from types import MappingProxyType
from typing import Any, Optional

from ..dialect.partition_capability import (
    PartitionCapability,
    resolve_partition_capability,
)
from ..expression.bases import iter_constrained_columns, referenced_columns
from ..suggestion.definitions import (
    ConstraintKind,
    PartitionPruningRequest,
    PartitionPruningSuggestion,
)

#: The neutral shape words the expression walk reports, mapped onto the
#: suggestion vocabulary this module owns. A shape the walk does not name is
#: ``OTHER``: honest about being unread, not a guess about being unusable.
_SHAPES = {"equality": ConstraintKind.EQUALITY, "range": ConstraintKind.RANGE}


def advise_partition_pruning(
    backend: Any, request: Any, where: Any = None
) -> Optional[PartitionPruningSuggestion]:
    """Answer whether the described operation will use the table's partitioning.

    Returns the answer, or ``None`` when no answer was reachable -- no partition
    key columns declared, no dialect to ask, a mode of ``UNSUPPORTED``, or a
    structurally absent protocol. The caller treats ``None`` as "keep the
    engine-neutral behaviour you had".

    The caller's request is never modified: the statement-side facts this
    function derives produce a new value.

    The first parameter also accepts a model for one development cycle: the
    spelling ``advise_partition_pruning(model, where, backend)`` is recognised
    by the model having a ``partition_request()`` of its own, the declaration
    is read through it, and a ``DeprecationWarning`` says so. Removed in
    ``release/v1.0.0.dev31``.
    """
    if hasattr(backend, "partition_request"):
        return _advise_from_model(backend, request, where)
    if not request.key_columns:
        return None
    dialect = getattr(backend, "dialect", None)
    if dialect is None:
        return None
    if resolve_partition_capability(dialect) is PartitionCapability.UNSUPPORTED:
        return None
    protocol = getattr(dialect, "suggest_partition_pruning", None)
    if not callable(protocol):
        return None
    return protocol(_completed_request(request, where))


def _completed_request(request: PartitionPruningRequest, where: Any) -> PartitionPruningRequest:
    """The request with the statement-side facts the WHERE tree states.

    ``constrained`` names the declared key columns the conditions mention, and
    ``constraint_kinds`` the shape each is mentioned in. The declaration half
    travels through untouched -- it was read once, by the layer that owns the
    declaration, and re-reading it here would be that drift all over again.
    """
    referenced = referenced_columns(where)
    constrained = tuple(name for name in request.key_columns if name in referenced)
    shapes = {
        name: shape
        for name, shape in iter_constrained_columns(where)
        if name in request.key_columns
    }
    kinds = {name: _SHAPES.get(shapes.get(name), ConstraintKind.OTHER) for name in constrained}
    return dataclasses.replace(
        request,
        constrained=constrained,
        constraint_kinds=MappingProxyType(kinds),
    )


def _advise_from_model(
    model: Any, where: Any, backend: Any
) -> Optional[PartitionPruningSuggestion]:
    """Deprecated: hand a model, and the declaration is read from it here.

    Kept for one development cycle so callers outside this repository that pass
    a model keep working. The new path builds the declaration half with the
    model's own ``partition_request()`` and passes it here as a value.
    """
    warnings.warn(
        "advise_partition_pruning no longer takes a model; pass the request "
        "the model's partition_request() returns",
        DeprecationWarning,
        stacklevel=3,
    )
    request_builder = getattr(model, "partition_request", None)
    if request_builder is None or where is None:
        return None
    return advise_partition_pruning(backend, request_builder(), where)


__all__ = [
    "advise_partition_pruning",
]
