# src/rhosocial/activerecord/backend/suggestion/protocols/alter_drop_sequence_suggestion.py
"""AlterDropSequenceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to drop a sequence.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterDropSequenceRequest, AlterDropSequenceSuggestion


@runtime_checkable
class AlterDropSequenceSuggestionSupport(Protocol):
    """Answers how to drop a sequence."""

    def suggest_alter_drop_sequence(
        self, request: AlterDropSequenceRequest
    ) -> AlterDropSequenceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
