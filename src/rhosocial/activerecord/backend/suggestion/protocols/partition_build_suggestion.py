# src/rhosocial/activerecord/backend/suggestion/protocols/partition_build_suggestion.py
"""PartitionBuildSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionBuildRequest, PartitionBuildSuggestion


@runtime_checkable
class PartitionBuildSuggestionSupport(Protocol):
    """Answers how to create the initial partitioning of a table."""

    def suggest_partition_build(self, request: PartitionBuildRequest) -> PartitionBuildSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
