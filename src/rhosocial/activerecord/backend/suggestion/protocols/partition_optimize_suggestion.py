# src/rhosocial/activerecord/backend/suggestion/protocols/partition_optimize_suggestion.py
"""PartitionOptimizeSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionOptimizeRequest, PartitionOptimizeSuggestion


@runtime_checkable
class PartitionOptimizeSuggestionSupport(Protocol):
    """Answers how to optimize or defragment one partition."""

    def suggest_partition_optimize(
        self, request: PartitionOptimizeRequest
    ) -> PartitionOptimizeSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
