# tests/support/partition_requests.py
"""Build a partition request from a legacy plan-shaped test object.

The suggestion protocols now take one explicit ``PartitionRequest``. Tests that
already carry a small plan double can keep it and let this adapter copy the
known fields into the request.
"""

from typing import Any, Dict

from rhosocial.activerecord.backend.suggestion import PartitionRequest

_FIELDS = (
    "table",
    "keys",
    "definitions",
    "names",
    "source",
    "target",
    "cutoff",
    "count",
    "mode",
    "partitions",
)

_FACTORIES = {
    "build": PartitionRequest.for_build,
    "add": PartitionRequest.for_add,
    "drop": PartitionRequest.for_drop,
    "split": PartitionRequest.for_split,
    "merge": PartitionRequest.for_merge,
    "retention": PartitionRequest.for_retention,
    "table_alter": PartitionRequest.for_table_alter,
    "table_drop": PartitionRequest.for_table_drop,
}


def request_for(intent: str, strategy: Any, plan: Any = None) -> PartitionRequest:
    """Build the request for ``intent`` from ``strategy`` and ``plan``."""
    fields: Dict[str, Any] = {}
    if plan is not None:
        if isinstance(plan, dict):
            for name in _FIELDS:
                if name in plan:
                    fields[name] = plan[name]
        else:
            for name in _FIELDS:
                value = getattr(plan, name, None)
                if value is not None:
                    fields[name] = value
    return _FACTORIES[intent](strategy, **fields)
