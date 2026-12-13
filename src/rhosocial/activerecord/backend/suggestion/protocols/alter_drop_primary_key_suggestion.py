# src/rhosocial/activerecord/backend/suggestion/protocols/alter_drop_primary_key_suggestion.py
"""AlterDropPrimaryKeySuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to drop the primary key.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterDropPrimaryKeyRequest, AlterDropPrimaryKeySuggestion


@runtime_checkable
class AlterDropPrimaryKeySuggestionSupport(Protocol):
    """Answers how to drop the primary key."""

    def suggest_alter_drop_primary_key(
        self, request: AlterDropPrimaryKeyRequest
    ) -> AlterDropPrimaryKeySuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
