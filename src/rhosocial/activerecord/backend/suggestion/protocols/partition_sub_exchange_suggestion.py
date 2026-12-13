# src/rhosocial/activerecord/backend/suggestion/protocols/partition_sub_exchange_suggestion.py
"""PartitionSubExchangeSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionSubExchangeRequest, PartitionSubExchangeSuggestion


@runtime_checkable
class PartitionSubExchangeSuggestionSupport(Protocol):
    """Answers how to exchange a subpartition with a table."""

    def suggest_partition_sub_exchange(
        self, request: PartitionSubExchangeRequest
    ) -> PartitionSubExchangeSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
