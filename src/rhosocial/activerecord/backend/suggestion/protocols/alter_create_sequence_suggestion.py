# src/rhosocial/activerecord/backend/suggestion/protocols/alter_create_sequence_suggestion.py
"""AlterCreateSequenceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to create a sequence.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterCreateSequenceRequest, AlterCreateSequenceSuggestion


@runtime_checkable
class AlterCreateSequenceSuggestionSupport(Protocol):
    """Answers how to create a sequence."""

    def suggest_alter_create_sequence(
        self, request: AlterCreateSequenceRequest
    ) -> AlterCreateSequenceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
