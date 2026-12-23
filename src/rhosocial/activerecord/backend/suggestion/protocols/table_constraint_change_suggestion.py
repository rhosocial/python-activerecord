# src/rhosocial/activerecord/backend/suggestion/protocols/table_constraint_change_suggestion.py
"""TableConstraintChangeSuggestionSupport protocol.

Backend suggestion capability: the dialect answers how to apply a table-level
constraint change (which may need a multi-step strategy on some engines).
"""

from typing import Protocol, runtime_checkable

from ..definitions.change_plan import (
    TableConstraintChangeRequest,
    TableConstraintChangeSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_TABLE_CONSTRAINT_CHANGE_REQUEST = TableConstraintChangeRequest()

@runtime_checkable
class TableConstraintChangeSuggestionSupport(Protocol):
    """Answers how to apply a table-level constraint change."""

    def suggest_table_constraint_change(
        self, request: TableConstraintChangeRequest = _DEFAULT_TABLE_CONSTRAINT_CHANGE_REQUEST
    ) -> TableConstraintChangeSuggestion:
        """Answer with an ordered expression chain, or a refusal with alternatives."""
        ...  # pragma: no cover
