# src/rhosocial/activerecord/backend/suggestion/protocols/alter_rename_table_suggestion.py
"""AlterRenameTableSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to rename the table.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterRenameTableRequest, AlterRenameTableSuggestion


@runtime_checkable
class AlterRenameTableSuggestionSupport(Protocol):
    """Answers how to rename the table."""

    def suggest_alter_rename_table(
        self, request: AlterRenameTableRequest
    ) -> AlterRenameTableSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
