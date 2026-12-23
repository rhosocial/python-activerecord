# src/rhosocial/activerecord/backend/suggestion/protocols/partition_merge_suggestion.py
"""PartitionMergeSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionMergeRequest, PartitionMergeSuggestion


@runtime_checkable
class PartitionMergeSuggestionSupport(Protocol):
    """Answers how to merge several partitions into one."""

    def suggest_partition_merge(self, request: PartitionMergeRequest) -> PartitionMergeSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
