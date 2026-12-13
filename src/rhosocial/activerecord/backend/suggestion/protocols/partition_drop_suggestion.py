# src/rhosocial/activerecord/backend/suggestion/protocols/partition_drop_suggestion.py
"""PartitionDropSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionDropRequest, PartitionDropSuggestion


@runtime_checkable
class PartitionDropSuggestionSupport(Protocol):
    """Answers how to drop one partition while keeping the table."""

    def suggest_partition_drop(self, request: PartitionDropRequest) -> PartitionDropSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
