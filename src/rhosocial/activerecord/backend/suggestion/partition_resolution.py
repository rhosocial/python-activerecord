# src/rhosocial/activerecord/backend/suggestion/partition_resolution.py
"""Resolve one partition operation to its suggestion protocol and answer.

Each operation has its own request class, its own protocol and its own
``suggest_*`` method; the table below is the single definition of that
pairing. It is keyed by the request class, never by a writable field:
``request.operation`` is only a read-only projection of the class.

A dialect that does not implement the operation's protocol gets
``implemented=False`` -- a structural skip, not an ``absent`` value: the
decision point does not exist for this backend.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from .definitions import (
    PartitionAddRequest,
    PartitionAnalyzeRequest,
    PartitionAttachRequest,
    PartitionBuildRequest,
    PartitionCheckRequest,
    PartitionCoalesceRequest,
    PartitionDetachRequest,
    PartitionDropRequest,
    PartitionExchangeRequest,
    PartitionMergeRequest,
    PartitionMoveRequest,
    PartitionOptimizeRequest,
    PartitionRebuildRequest,
    PartitionRemovePartitioningRequest,
    PartitionRepairRequest,
    PartitionRetentionRequest,
    PartitionSplitRequest,
    PartitionSubAddRequest,
    PartitionSubCoalesceRequest,
    PartitionSubDropRequest,
    PartitionSubExchangeRequest,
    PartitionSubMergeRequest,
    PartitionSubMoveRequest,
    PartitionSubSplitRequest,
    PartitionSuggestionResolution,
    PartitionTableDropRequest,
    PartitionTruncateRequest,
)
from .definitions import (
    PartitionAddSuggestion,
    PartitionAnalyzeSuggestion,
    PartitionAttachSuggestion,
    PartitionBuildSuggestion,
    PartitionCheckSuggestion,
    PartitionCoalesceSuggestion,
    PartitionDetachSuggestion,
    PartitionDropSuggestion,
    PartitionExchangeSuggestion,
    PartitionMergeSuggestion,
    PartitionMoveSuggestion,
    PartitionOptimizeSuggestion,
    PartitionRebuildSuggestion,
    PartitionRemovePartitioningSuggestion,
    PartitionRepairSuggestion,
    PartitionRetentionSuggestion,
    PartitionSplitSuggestion,
    PartitionSubAddSuggestion,
    PartitionSubCoalesceSuggestion,
    PartitionSubDropSuggestion,
    PartitionSubExchangeSuggestion,
    PartitionSubMergeSuggestion,
    PartitionSubMoveSuggestion,
    PartitionSubSplitSuggestion,
    PartitionTableDropSuggestion,
    PartitionTruncateSuggestion,
)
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

#: One entry per operation: (protocol, the call that invokes its method, value class).
_Entry = Tuple[type, Callable[[Any, Any], Any], type]
_REQUEST_PROTOCOLS: Dict[type, _Entry] = {
    PartitionBuildRequest: (
        PartitionBuildSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_build(request),
        PartitionBuildSuggestion,
    ),
    PartitionAddRequest: (
        PartitionAddSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_add(request),
        PartitionAddSuggestion,
    ),
    PartitionDropRequest: (
        PartitionDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_drop(request),
        PartitionDropSuggestion,
    ),
    PartitionTruncateRequest: (
        PartitionTruncateSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_truncate(request),
        PartitionTruncateSuggestion,
    ),
    PartitionDetachRequest: (
        PartitionDetachSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_detach(request),
        PartitionDetachSuggestion,
    ),
    PartitionAttachRequest: (
        PartitionAttachSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_attach(request),
        PartitionAttachSuggestion,
    ),
    PartitionExchangeRequest: (
        PartitionExchangeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_exchange(request),
        PartitionExchangeSuggestion,
    ),
    PartitionSplitRequest: (
        PartitionSplitSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_split(request),
        PartitionSplitSuggestion,
    ),
    PartitionMergeRequest: (
        PartitionMergeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_merge(request),
        PartitionMergeSuggestion,
    ),
    PartitionCoalesceRequest: (
        PartitionCoalesceSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_coalesce(request),
        PartitionCoalesceSuggestion,
    ),
    PartitionRemovePartitioningRequest: (
        PartitionRemovePartitioningSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_remove_partitioning(request),
        PartitionRemovePartitioningSuggestion,
    ),
    PartitionMoveRequest: (
        PartitionMoveSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_move(request),
        PartitionMoveSuggestion,
    ),
    PartitionAnalyzeRequest: (
        PartitionAnalyzeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_analyze(request),
        PartitionAnalyzeSuggestion,
    ),
    PartitionCheckRequest: (
        PartitionCheckSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_check(request),
        PartitionCheckSuggestion,
    ),
    PartitionOptimizeRequest: (
        PartitionOptimizeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_optimize(request),
        PartitionOptimizeSuggestion,
    ),
    PartitionRebuildRequest: (
        PartitionRebuildSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_rebuild(request),
        PartitionRebuildSuggestion,
    ),
    PartitionRepairRequest: (
        PartitionRepairSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_repair(request),
        PartitionRepairSuggestion,
    ),
    PartitionRetentionRequest: (
        PartitionRetentionSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_retention(request),
        PartitionRetentionSuggestion,
    ),
    PartitionTableDropRequest: (
        PartitionTableDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_table_drop(request),
        PartitionTableDropSuggestion,
    ),
    PartitionSubAddRequest: (
        PartitionSubAddSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_add(request),
        PartitionSubAddSuggestion,
    ),
    PartitionSubDropRequest: (
        PartitionSubDropSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_drop(request),
        PartitionSubDropSuggestion,
    ),
    PartitionSubSplitRequest: (
        PartitionSubSplitSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_split(request),
        PartitionSubSplitSuggestion,
    ),
    PartitionSubMergeRequest: (
        PartitionSubMergeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_merge(request),
        PartitionSubMergeSuggestion,
    ),
    PartitionSubMoveRequest: (
        PartitionSubMoveSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_move(request),
        PartitionSubMoveSuggestion,
    ),
    PartitionSubExchangeRequest: (
        PartitionSubExchangeSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_exchange(request),
        PartitionSubExchangeSuggestion,
    ),
    PartitionSubCoalesceRequest: (
        PartitionSubCoalesceSuggestionSupport,
        lambda dialect, request: dialect.suggest_partition_sub_coalesce(request),
        PartitionSubCoalesceSuggestion,
    ),
}


def resolve_partition_suggestion(dialect: Any, request: Any) -> PartitionSuggestionResolution:
    """Consume one partition operation's suggestion, keeping structure distinct.

    Each operation has its own request class, protocol and method. A dialect
    that does not implement the operation's protocol gets
    ``implemented=False`` -- that is a structural skip, not an ``absent``
    value: the decision point does not exist for this backend. When the
    protocol is present, the backend's answer is carried through unchanged;
    its ``status``/``state`` vocabulary already distinguishes a valued chain,
    an absorbed answer, no action and a refusal with alternatives.
    """
    entry = _REQUEST_PROTOCOLS.get(type(request))
    if entry is None:
        raise TypeError(
            "no partition suggestion protocol for "
            f"{type(request).__name__}; pass one of the Partition*Request classes"
        )
    protocol, invoke, value_class = entry
    if not isinstance(dialect, protocol):
        return PartitionSuggestionResolution(implemented=False)
    answer = invoke(dialect, request)
    if not isinstance(answer, value_class):
        raise TypeError(
            f"{type(dialect).__name__} must answer "
            f"{type(request).OPERATION.value} with {value_class.__name__}, "
            f"got {type(answer).__name__}"
        )
    return PartitionSuggestionResolution(implemented=True, answer=answer)


def partition_suggestion_operations(dialect: Any, request: Any) -> Optional[List[Any]]:
    """The ordered expression chain a backend suggests for a partition request.

    Returns ``None`` when the dialect has no matching suggestion protocol, or
    when the answer is not actionable (absorbed, no action, refused). For
    callers that must tell those apart, use
    :func:`resolve_partition_suggestion` instead.
    """
    resolution = resolve_partition_suggestion(dialect, request)
    if not resolution.implemented or resolution.answer is None:
        return None
    if not resolution.answer.is_actionable:
        return None
    return list(resolution.answer.operations)


__all__ = ["resolve_partition_suggestion", "partition_suggestion_operations"]
