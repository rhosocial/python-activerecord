# src/rhosocial/activerecord/backend/suggestion/protocols/alter_reorder_column_suggestion.py
"""AlterReorderColumnSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to move a column.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterReorderColumnRequest, AlterReorderColumnSuggestion


@runtime_checkable
class AlterReorderColumnSuggestionSupport(Protocol):
    """Answers how to move a column."""

    def suggest_alter_reorder_column(
        self, request: AlterReorderColumnRequest
    ) -> AlterReorderColumnSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
