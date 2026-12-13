# src/rhosocial/activerecord/backend/suggestion/protocols/alter_rename_constraint_suggestion.py
"""AlterRenameConstraintSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to rename a table constraint.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterRenameConstraintRequest, AlterRenameConstraintSuggestion


@runtime_checkable
class AlterRenameConstraintSuggestionSupport(Protocol):
    """Answers how to rename a table constraint."""

    def suggest_alter_rename_constraint(
        self, request: AlterRenameConstraintRequest
    ) -> AlterRenameConstraintSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
