# tests/support/partition_requests.py
"""Build a partition-maintenance request from a legacy plan-shaped test object.

The suggestion protocol takes one explicit ``Partition<Operation>Request``.
Tests that already carry a small plan double can keep it and let this adapter
copy the known fields into the request. Only fields the chosen operation's
request class declares are copied, so a shared plan double is safe.
"""

from typing import Any, Dict, Tuple

from rhosocial.activerecord.backend.suggestion import (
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
    PartitionRequestBase,
    PartitionRetentionRequest,
    PartitionSplitRequest,
    PartitionSubAddRequest,
    PartitionSubCoalesceRequest,
    PartitionSubDropRequest,
    PartitionSubExchangeRequest,
    PartitionSubMergeRequest,
    PartitionSubMoveRequest,
    PartitionSubSplitRequest,
    PartitionTableDropRequest,
    PartitionTruncateRequest,
)

_FIELDS: Dict[str, Tuple[str, ...]] = {
    "build": (
        "keys",
        "definitions",
        "count",
        "interval",
        "cluster_keys",
        "subpartition",
        "source",
    ),
    "add": ("names", "definitions", "source", "target", "subpartition"),
    "drop": ("names",),
    "truncate": ("names",),
    "detach": ("names", "target", "concurrently", "finalize"),
    "attach": ("names", "definitions", "target", "source"),
    "exchange": ("names", "target", "validation", "including_indexes"),
    "split": ("source", "target", "definitions"),
    "merge": ("source", "target", "names"),
    "coalesce": ("count",),
    "remove_partitioning": (),
    "move": ("names", "destination", "destination_kind"),
    "analyze": ("names",),
    "check": ("names",),
    "optimize": ("names",),
    "rebuild": ("names",),
    "repair": ("names",),
    "retention": ("definitions", "names", "cutoff"),
    "table_drop": (),
    "sub_add": ("names", "definitions"),
    "sub_drop": ("names",),
    "sub_split": ("source", "target", "definitions"),
    "sub_merge": ("names", "target"),
    "sub_move": ("names", "destination", "destination_kind"),
    "sub_exchange": ("names", "target", "validation"),
    "sub_coalesce": ("count",),
}

_CLASSES = {
    "build": PartitionBuildRequest,
    "add": PartitionAddRequest,
    "drop": PartitionDropRequest,
    "truncate": PartitionTruncateRequest,
    "detach": PartitionDetachRequest,
    "attach": PartitionAttachRequest,
    "exchange": PartitionExchangeRequest,
    "split": PartitionSplitRequest,
    "merge": PartitionMergeRequest,
    "coalesce": PartitionCoalesceRequest,
    "remove_partitioning": PartitionRemovePartitioningRequest,
    "move": PartitionMoveRequest,
    "analyze": PartitionAnalyzeRequest,
    "check": PartitionCheckRequest,
    "optimize": PartitionOptimizeRequest,
    "rebuild": PartitionRebuildRequest,
    "repair": PartitionRepairRequest,
    "retention": PartitionRetentionRequest,
    "table_drop": PartitionTableDropRequest,
    "sub_add": PartitionSubAddRequest,
    "sub_drop": PartitionSubDropRequest,
    "sub_split": PartitionSubSplitRequest,
    "sub_merge": PartitionSubMergeRequest,
    "sub_move": PartitionSubMoveRequest,
    "sub_exchange": PartitionSubExchangeRequest,
    "sub_coalesce": PartitionSubCoalesceRequest,
}


def request_for(intent: str, strategy: Any, plan: Any = None) -> PartitionRequestBase:
    """Build the request for ``intent`` from ``strategy`` and ``plan``."""
    fields: Dict[str, Any] = {}
    if plan is not None:
        allowed = _FIELDS[intent]
        if isinstance(plan, dict):
            for name in allowed:
                if name in plan:
                    fields[name] = plan[name]
        else:
            for name in allowed:
                value = getattr(plan, name, None)
                if value is not None:
                    fields[name] = value
    return _CLASSES[intent](strategy=strategy, **fields)
