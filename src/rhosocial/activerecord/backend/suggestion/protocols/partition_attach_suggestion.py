# src/rhosocial/activerecord/backend/suggestion/protocols/partition_attach_suggestion.py
"""PartitionAttachSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to spell this
partition operation. A backend either implements it or it does not -- there is
no third state, and "this backend does not support this operation" is answered
by the protocol being absent, not by a value.
"""

from typing import Protocol, runtime_checkable

from ..definitions import PartitionAttachRequest, PartitionAttachSuggestion


@runtime_checkable
class PartitionAttachSuggestionSupport(Protocol):
    """Answers how to attach a standalone table as a partition."""

    def suggest_partition_attach(
        self, request: PartitionAttachRequest
    ) -> PartitionAttachSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
