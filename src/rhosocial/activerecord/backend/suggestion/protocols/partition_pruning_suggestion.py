# src/rhosocial/activerecord/backend/suggestion/protocols/partition_pruning_suggestion.py
"""Whether an operation will use the engine's partitioning.

Efficiency advice (rule S15): the value names the decision, the caller executes
it. The answer is pure over the request facts -- no I/O, no EXPLAIN, no
statistics -- and it never refuses: a not-used verdict makes the caller warn
and run the statement unoptimized, never reject it.
"""

from typing import Protocol, runtime_checkable

from ..definitions.partition import (
    PartitionPruningRequest,
    PartitionPruningSuggestion,
)


@runtime_checkable
class PartitionPruningSuggestionSupport(Protocol):
    """Answer whether a DQL/DML operation will use the partition layout.

    Consulted only for a dialect whose partition mode is ``NATIVE`` or
    ``AUTOMATIC`` (the consumer reads that mode from the capability switches
    first); a backend that does not implement this protocol is structurally
    absent, and the engine-neutral advisory stays in place for it.
    """

    def suggest_partition_pruning(
        self, request: PartitionPruningRequest
    ) -> PartitionPruningSuggestion:
        """Whether the described operation prunes, and what to do if it does not."""
        ...  # pragma: no cover


__all__ = ["PartitionPruningSuggestionSupport"]
