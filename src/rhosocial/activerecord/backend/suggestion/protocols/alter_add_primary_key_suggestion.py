# src/rhosocial/activerecord/backend/suggestion/protocols/alter_add_primary_key_suggestion.py
"""AlterAddPrimaryKeySuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to add the primary key.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterAddPrimaryKeyRequest, AlterAddPrimaryKeySuggestion


@runtime_checkable
class AlterAddPrimaryKeySuggestionSupport(Protocol):
    """Answers how to add the primary key."""

    def suggest_alter_add_primary_key(
        self, request: AlterAddPrimaryKeyRequest
    ) -> AlterAddPrimaryKeySuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
