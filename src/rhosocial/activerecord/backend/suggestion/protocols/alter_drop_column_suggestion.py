# src/rhosocial/activerecord/backend/suggestion/protocols/alter_drop_column_suggestion.py
"""AlterDropColumnSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to drop a column.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterDropColumnRequest, AlterDropColumnSuggestion


@runtime_checkable
class AlterDropColumnSuggestionSupport(Protocol):
    """Answers how to drop a column."""

    def suggest_alter_drop_column(
        self, request: AlterDropColumnRequest
    ) -> AlterDropColumnSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
