# src/rhosocial/activerecord/backend/suggestion/protocols/partition_remove_partitioning_suggestion.py
"""PartitionRemovePartitioningSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionRemovePartitioningRequest, PartitionRemovePartitioningSuggestion


@runtime_checkable
class PartitionRemovePartitioningSuggestionSupport(Protocol):
    """Answers how to remove partitioning while keeping the data."""

    def suggest_partition_remove_partitioning(
        self, request: PartitionRemovePartitioningRequest
    ) -> PartitionRemovePartitioningSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
