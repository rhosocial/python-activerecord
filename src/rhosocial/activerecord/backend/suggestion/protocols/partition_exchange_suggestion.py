# src/rhosocial/activerecord/backend/suggestion/protocols/partition_exchange_suggestion.py
"""PartitionExchangeSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionExchangeRequest, PartitionExchangeSuggestion


@runtime_checkable
class PartitionExchangeSuggestionSupport(Protocol):
    """Answers how to exchange a partition with a standalone table."""

    def suggest_partition_exchange(
        self, request: PartitionExchangeRequest
    ) -> PartitionExchangeSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
