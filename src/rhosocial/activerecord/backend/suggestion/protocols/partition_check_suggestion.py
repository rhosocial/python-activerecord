# src/rhosocial/activerecord/backend/suggestion/protocols/partition_check_suggestion.py
"""PartitionCheckSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionCheckRequest, PartitionCheckSuggestion


@runtime_checkable
class PartitionCheckSuggestionSupport(Protocol):
    """Answers how to check one partition for errors."""

    def suggest_partition_check(self, request: PartitionCheckRequest) -> PartitionCheckSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
