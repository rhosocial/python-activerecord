# src/rhosocial/activerecord/backend/suggestion/protocols/alter_alter_sequence_suggestion.py
"""AlterAlterSequenceSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to change a sequence.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterAlterSequenceRequest, AlterAlterSequenceSuggestion


@runtime_checkable
class AlterAlterSequenceSuggestionSupport(Protocol):
    """Answers how to change a sequence."""

    def suggest_alter_alter_sequence(
        self, request: AlterAlterSequenceRequest
    ) -> AlterAlterSequenceSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
