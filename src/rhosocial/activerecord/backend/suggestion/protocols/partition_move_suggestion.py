# src/rhosocial/activerecord/backend/suggestion/protocols/partition_move_suggestion.py
"""PartitionMoveSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionMoveRequest, PartitionMoveSuggestion


@runtime_checkable
class PartitionMoveSuggestionSupport(Protocol):
    """Answers how to move a partition to another destination."""

    def suggest_partition_move(self, request: PartitionMoveRequest) -> PartitionMoveSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
