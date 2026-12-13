# src/rhosocial/activerecord/backend/suggestion/protocols/alter_rename_index_suggestion.py
"""AlterRenameIndexSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to rename an index.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterRenameIndexRequest, AlterRenameIndexSuggestion


@runtime_checkable
class AlterRenameIndexSuggestionSupport(Protocol):
    """Answers how to rename an index."""

    def suggest_alter_rename_index(
        self, request: AlterRenameIndexRequest
    ) -> AlterRenameIndexSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
