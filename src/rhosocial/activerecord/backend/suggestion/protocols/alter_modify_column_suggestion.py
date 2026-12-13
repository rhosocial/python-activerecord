# src/rhosocial/activerecord/backend/suggestion/protocols/alter_modify_column_suggestion.py
"""AlterModifyColumnSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to change a column's declaration.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterModifyColumnRequest, AlterModifyColumnSuggestion


@runtime_checkable
class AlterModifyColumnSuggestionSupport(Protocol):
    """Answers how to change a column's declaration."""

    def suggest_alter_modify_column(
        self, request: AlterModifyColumnRequest
    ) -> AlterModifyColumnSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
