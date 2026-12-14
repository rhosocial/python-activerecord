# src/rhosocial/activerecord/backend/suggestion/protocols/column_reorder_suggestion.py
"""ColumnReorderSuggestionSupport protocol.

Backend suggestion capability: the dialect answers how to reorder columns on
an order-sensitive engine, from the facts in the request. It answers only the
"how"; the caller owns the plan.
"""

from typing import Protocol, runtime_checkable

from ..definitions.change_plan import ColumnReorderRequest, ColumnReorderSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_REORDER_REQUEST = ColumnReorderRequest()

@runtime_checkable
class ColumnReorderSuggestionSupport(Protocol):
    """Answers how to reorder columns on an order-sensitive engine."""

    def suggest_column_reorder(
        self, request: ColumnReorderRequest = _DEFAULT_COLUMN_REORDER_REQUEST
    ) -> ColumnReorderSuggestion:
        """Answer with an ordered expression chain, or a refusal with alternatives."""
        ...  # pragma: no cover
