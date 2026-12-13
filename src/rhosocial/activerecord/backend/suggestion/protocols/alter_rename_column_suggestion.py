# src/rhosocial/activerecord/backend/suggestion/protocols/alter_rename_column_suggestion.py
"""AlterRenameColumnSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to rename a column.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterRenameColumnRequest, AlterRenameColumnSuggestion


@runtime_checkable
class AlterRenameColumnSuggestionSupport(Protocol):
    """Answers how to rename a column."""

    def suggest_alter_rename_column(
        self, request: AlterRenameColumnRequest
    ) -> AlterRenameColumnSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
