# src/rhosocial/activerecord/backend/suggestion/partition_resolution.py
"""Resolve one partition operation to its suggestion protocol and answer.

Each operation has its own protocol and its own ``suggest_*`` method; the
table below is the single definition of that pairing. A dialect that does not
implement the operation's protocol gets ``implemented=False`` -- a structural
skip, not an ``absent`` value: the decision point does not exist for this
backend.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Tuple

from .definitions import PartitionRequest, PartitionSuggestionResolution
from .protocols import (
    PartitionAddSuggestionSupport,
    PartitionAnalyzeSuggestionSupport,
    PartitionAttachSuggestionSupport,
    PartitionBuildSuggestionSupport,
    PartitionCheckSuggestionSupport,
    PartitionCoalesceSuggestionSupport,
    PartitionDetachSuggestionSupport,
    PartitionDropSuggestionSupport,
    PartitionExchangeSuggestionSupport,
    PartitionMergeSuggestionSupport,
    PartitionMoveSuggestionSupport,
    PartitionOptimizeSuggestionSupport,
    PartitionRebuildSuggestionSupport,
    PartitionRemovePartitioningSuggestionSupport,
    PartitionRepairSuggestionSupport,
    PartitionRetentionSuggestionSupport,
    PartitionSplitSuggestionSupport,
    PartitionSubAddSuggestionSupport,
    PartitionSubCoalesceSuggestionSupport,
    PartitionSubDropSuggestionSupport,
    PartitionSubExchangeSuggestionSupport,
    PartitionSubMergeSuggestionSupport,
    PartitionSubMoveSuggestionSupport,
    PartitionSubSplitSuggestionSupport,
    PartitionTableDropSuggestionSupport,
    PartitionTruncateSuggestionSupport,
)

#: operation -> (protocol, the call that invokes its declared method).
_OPERATION_PROTOCOLS: Dict[str, Tuple[type, Callable[[Any, PartitionRequest], Any]]] = {
    "build": (
        PartitionBuildSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_build(request),
    ),
    "add": (
        PartitionAddSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_add(request),
    ),
    "drop": (
        PartitionDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_drop(request),
    ),
    "truncate": (
        PartitionTruncateSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_truncate(request),
    ),
    "detach": (
        PartitionDetachSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_detach(request),
    ),
    "attach": (
        PartitionAttachSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_attach(request),
    ),
    "exchange": (
        PartitionExchangeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_exchange(request),
    ),
    "split": (
        PartitionSplitSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_split(request),
    ),
    "merge": (
        PartitionMergeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_merge(request),
    ),
    "coalesce": (
        PartitionCoalesceSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_coalesce(request),
    ),
    "remove_partitioning": (
        PartitionRemovePartitioningSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_remove_partitioning(request),
    ),
    "move": (
        PartitionMoveSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_move(request),
    ),
    "analyze": (
        PartitionAnalyzeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_analyze(request),
    ),
    "check": (
        PartitionCheckSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_check(request),
    ),
    "optimize": (
        PartitionOptimizeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_optimize(request),
    ),
    "rebuild": (
        PartitionRebuildSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_rebuild(request),
    ),
    "repair": (
        PartitionRepairSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_repair(request),
    ),
    "retention": (
        PartitionRetentionSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_retention(request),
    ),
    "table_drop": (
        PartitionTableDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_table_drop(request),
    ),
    "sub_add": (
        PartitionSubAddSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_add(request),
    ),
    "sub_drop": (
        PartitionSubDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_drop(request),
    ),
    "sub_split": (
        PartitionSubSplitSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_split(request),
    ),
    "sub_merge": (
        PartitionSubMergeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_merge(request),
    ),
    "sub_move": (
        PartitionSubMoveSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_move(request),
    ),
    "sub_exchange": (
        PartitionSubExchangeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_exchange(request),
    ),
    "sub_coalesce": (
        PartitionSubCoalesceSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_coalesce(request),
    ),
}


def resolve_partition_suggestion(
    dialect: Any, request: PartitionRequest
) -> PartitionSuggestionResolution:
    """Consume one partition operation's suggestion, keeping structure distinct.

    Each operation has its own protocol and its own method. A dialect that does
    not implement the operation's protocol gets ``implemented=False`` -- that is
    a structural skip, not an ``absent`` value: the decision point does not
    exist for this backend. When the protocol is present, the backend's answer
    is carried through unchanged; its ``status``/``state`` vocabulary already
    distinguishes a valued chain, an absorbed answer, no action and a refusal
    with alternatives.
    """
    protocol, invoke = _OPERATION_PROTOCOLS[request.operation.value]
    if not isinstance(dialect, protocol):
        return PartitionSuggestionResolution(implemented=False)
    return PartitionSuggestionResolution(implemented=True, answer=invoke(dialect, request))


__all__ = ["resolve_partition_suggestion"]
