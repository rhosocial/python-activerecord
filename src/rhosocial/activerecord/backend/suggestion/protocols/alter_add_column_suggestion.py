# src/rhosocial/activerecord/backend/suggestion/protocols/alter_add_column_suggestion.py
"""AlterAddColumnSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to add a column.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterAddColumnRequest, AlterAddColumnSuggestion


@runtime_checkable
class AlterAddColumnSuggestionSupport(Protocol):
    """Answers how to add a column."""

    def suggest_alter_add_column(self, request: AlterAddColumnRequest) -> AlterAddColumnSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
