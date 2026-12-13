# src/rhosocial/activerecord/backend/suggestion/protocols/alter_add_constraint_suggestion.py
"""AlterAddConstraintSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to add a table constraint.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterAddConstraintRequest, AlterAddConstraintSuggestion


@runtime_checkable
class AlterAddConstraintSuggestionSupport(Protocol):
    """Answers how to add a table constraint."""

    def suggest_alter_add_constraint(
        self, request: AlterAddConstraintRequest
    ) -> AlterAddConstraintSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
