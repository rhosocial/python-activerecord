# src/rhosocial/activerecord/backend/suggestion/protocols/partition_detach_suggestion.py
"""PartitionDetachSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionDetachRequest, PartitionDetachSuggestion


@runtime_checkable
class PartitionDetachSuggestionSupport(Protocol):
    """Answers how to detach a partition as a standalone table."""

    def suggest_partition_detach(
        self, request: PartitionDetachRequest
    ) -> PartitionDetachSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
