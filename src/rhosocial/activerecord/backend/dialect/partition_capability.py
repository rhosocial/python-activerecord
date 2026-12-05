# src/rhosocial/activerecord/backend/dialect/partition_capability.py
"""Consumer-side vocabulary for how a backend relates to table partitioning.

The capability layer answers two booleans -- ``supports_table_partitioning()``
(partition DDL exists and is addressable) and
``supports_automatic_partitioning()`` (the engine partitions and manages
storage on its own, with no DDL to target). Neither alone names the three
distinct situations a consumer must tell apart: addressable partition DDL,
engine-managed partitioning, and no partitioning at all. This vocabulary names
the three, and :func:`resolve_partition_capability` derives one from the
booleans in a single place.

This module is deliberately *consumer-side*: no dialect method answers the
three-way question, so there is no second declaration of the same facts to
drift from the switches. A dialect states what it can do; the caller decides
what that means for a decision point.
"""

from enum import Enum
from typing import Any


class PartitionCapability(str, Enum):
    """How a backend relates to table partitioning."""

    #: A member *is* the word it carries; ``Enum.__str__`` would say
    #: ``PartitionCapability.NATIVE`` instead. Stated once here.
    __str__ = str.__str__

    #: The dialect renders partition DDL that the caller can address by name or
    #: id: the caller chooses the strategy and the boundaries, and can name or
    #: target the resulting partitions afterwards.
    NATIVE = "native"

    #: The engine partitions and manages storage itself (for example
    #: micro-partitions and clustering). No partition DDL exists, so there is
    #: nothing for the caller to name, create, or target.
    AUTOMATIC = "automatic"

    #: No partitioning at all: the backend stores every table as a single
    #: unpartitioned unit.
    UNSUPPORTED = "unsupported"


def resolve_partition_capability(target: Any) -> PartitionCapability:
    """Derive the partition mode from the capability switches on *target*.

    The one derivation point, shared by every consumer (the migration context
    today, the query layer when it adopts the pruning advice): addressable
    partition DDL wins over engine-managed partitioning, and a target that
    exposes neither switch fails closed to ``UNSUPPORTED`` -- no partition DDL
    is ever invented for a backend whose partitioning model is unknown.
    """
    native = getattr(target, "supports_table_partitioning", None)
    if callable(native) and native() is True:
        return PartitionCapability.NATIVE
    automatic = getattr(target, "supports_automatic_partitioning", None)
    if callable(automatic) and automatic() is True:
        return PartitionCapability.AUTOMATIC
    return PartitionCapability.UNSUPPORTED


__all__ = [
    "PartitionCapability",
    "resolve_partition_capability",
]
