# src/rhosocial/activerecord/backend/suggestion/protocols/table_index_change_suggestion.py
"""TableIndexChangeSuggestionSupport protocol.

Backend suggestion capability: the dialect answers how to apply a table-level
index change (create/drop/replace may need an ordered action chain).
"""

from typing import Protocol, runtime_checkable

from ..definitions.change_plan import TableIndexChangeRequest, TableIndexChangeSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_TABLE_INDEX_CHANGE_REQUEST = TableIndexChangeRequest()

@runtime_checkable
class TableIndexChangeSuggestionSupport(Protocol):
    """Answers how to apply a table-level index change."""

    def suggest_table_index_change(
        self, request: TableIndexChangeRequest = _DEFAULT_TABLE_INDEX_CHANGE_REQUEST
    ) -> TableIndexChangeSuggestion:
        """Answer with an ordered expression chain, or a refusal with alternatives."""
        ...  # pragma: no cover
