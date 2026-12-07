# src/rhosocial/activerecord/backend/suggestion/protocols/partition_table_drop_suggestion.py
"""PartitionTableDropSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""
from typing import Protocol, runtime_checkable

from ..definitions import PartitionTableDropSuggestion


@runtime_checkable
class PartitionTableDropSuggestionSupport(Protocol):
    """The dialect's suggested action chain for this partition operation."""

    def suggest_partition_table_drop(self, request: "PartitionRequest") -> PartitionTableDropSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
