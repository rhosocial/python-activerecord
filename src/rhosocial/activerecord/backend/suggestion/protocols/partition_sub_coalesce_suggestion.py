# src/rhosocial/activerecord/backend/suggestion/protocols/partition_sub_coalesce_suggestion.py
"""PartitionSubCoalesceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""
from typing import Protocol, runtime_checkable

from ..definitions import PartitionSubCoalesceSuggestion


@runtime_checkable
class PartitionSubCoalesceSuggestionSupport(Protocol):
    """The dialect's suggested action chain for this partition operation."""

    def suggest_partition_sub_coalesce(self, request: "PartitionRequest") -> PartitionSubCoalesceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
