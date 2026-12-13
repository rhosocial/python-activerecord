# src/rhosocial/activerecord/backend/suggestion/protocols/partition_sub_coalesce_suggestion.py
"""PartitionSubCoalesceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionSubCoalesceRequest, PartitionSubCoalesceSuggestion


@runtime_checkable
class PartitionSubCoalesceSuggestionSupport(Protocol):
    """Answers how to coalesce adjacent subpartitions."""

    def suggest_partition_sub_coalesce(
        self, request: PartitionSubCoalesceRequest
    ) -> PartitionSubCoalesceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
