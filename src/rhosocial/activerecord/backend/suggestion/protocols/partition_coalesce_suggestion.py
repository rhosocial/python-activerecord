# src/rhosocial/activerecord/backend/suggestion/protocols/partition_coalesce_suggestion.py
"""PartitionCoalesceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionCoalesceRequest, PartitionCoalesceSuggestion


@runtime_checkable
class PartitionCoalesceSuggestionSupport(Protocol):
    """Answers how to coalesce adjacent partitions."""

    def suggest_partition_coalesce(
        self, request: PartitionCoalesceRequest
    ) -> PartitionCoalesceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
