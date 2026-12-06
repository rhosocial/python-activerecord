# tests/support/partition_requests.py
"""Build a partition-maintenance request from a legacy plan-shaped test object.

The suggestion protocol takes one explicit ``PartitionRequest``. Tests that
already carry a small plan double can keep it and let this adapter copy the
known fields into the request. Only fields the chosen operation's constructor
accepts are copied, so a shared plan double is safe.
"""

from typing import Any, Dict, Tuple

from rhosocial.activerecord.backend.suggestion import PartitionRequest

_FIELDS: Dict[str, Tuple[str, ...]] = {
    "build": (
        "keys",
        "definitions",
        "count",
        "subpartition",
        "interval",
        "cluster_keys",
        "source",
    ),
    "add": ("table", "names", "definitions", "source", "subpartition"),
    "drop": ("table", "names"),
    "truncate": ("table", "names"),
    "detach": ("table", "names", "target", "concurrently", "finalize"),
    "attach": ("table", "names", "definitions", "target", "source"),
    "exchange": ("table", "names", "target", "validation", "including_indexes"),
    "split": ("table", "source", "target", "definitions"),
    "merge": ("table", "source", "target", "names", "count"),
    "coalesce": ("table", "count"),
    "remove_partitioning": ("table",),
    "move": ("table", "names", "destination", "destination_kind"),
    "analyze": ("table", "names"),
    "check": ("table", "names"),
    "optimize": ("table", "names"),
    "rebuild": ("table", "names"),
    "repair": ("table", "names"),
    "retention": ("table", "definitions", "names", "cutoff"),
    "table_drop": ("table",),
}

_FACTORIES = {
    "build": PartitionRequest.for_build,
    "add": PartitionRequest.for_add,
    "drop": PartitionRequest.for_drop,
    "truncate": PartitionRequest.for_truncate,
    "detach": PartitionRequest.for_detach,
    "attach": PartitionRequest.for_attach,
    "exchange": PartitionRequest.for_exchange,
    "split": PartitionRequest.for_split,
    "merge": PartitionRequest.for_merge,
    "coalesce": PartitionRequest.for_coalesce,
    "remove_partitioning": PartitionRequest.for_remove_partitioning,
    "move": PartitionRequest.for_move,
    "analyze": PartitionRequest.for_analyze,
    "check": PartitionRequest.for_check,
    "optimize": PartitionRequest.for_optimize,
    "rebuild": PartitionRequest.for_rebuild,
    "repair": PartitionRequest.for_repair,
    "retention": PartitionRequest.for_retention,
    "table_drop": PartitionRequest.for_table_drop,
}


def request_for(intent: str, strategy: Any, plan: Any = None) -> PartitionRequest:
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
    return _FACTORIES[intent](strategy, **fields)
