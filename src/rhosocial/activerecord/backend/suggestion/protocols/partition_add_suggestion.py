# src/rhosocial/activerecord/backend/suggestion/protocols/partition_add_suggestion.py
"""PartitionAddSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionAddRequest, PartitionAddSuggestion


@runtime_checkable
class PartitionAddSuggestionSupport(Protocol):
    """Answers how to add one partition to a partitioned table."""

    def suggest_partition_add(self, request: PartitionAddRequest) -> PartitionAddSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
