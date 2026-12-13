# src/rhosocial/activerecord/backend/suggestion/protocols/alter_drop_constraint_suggestion.py
"""AlterDropConstraintSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to drop a table constraint.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterDropConstraintRequest, AlterDropConstraintSuggestion


@runtime_checkable
class AlterDropConstraintSuggestionSupport(Protocol):
    """Answers how to drop a table constraint."""

    def suggest_alter_drop_constraint(
        self, request: AlterDropConstraintRequest
    ) -> AlterDropConstraintSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
