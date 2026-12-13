# src/rhosocial/activerecord/backend/suggestion/protocols/alter_partition_suggestion.py
"""AlterPartitionSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to maintain the partitioning.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterPartitionRequest, AlterPartitionSuggestion


@runtime_checkable
class AlterPartitionSuggestionSupport(Protocol):
    """Answers how to maintain the partitioning."""

    def suggest_alter_partition(self, request: AlterPartitionRequest) -> AlterPartitionSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
