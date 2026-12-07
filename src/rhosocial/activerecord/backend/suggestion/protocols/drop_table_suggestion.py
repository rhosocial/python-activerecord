# src/rhosocial/activerecord/backend/suggestion/protocols/drop_table_suggestion.py
"""DropTableSuggestionSupport protocol.

The delete-side counterpart of ``CreateTableSuggestionSupport``: the dialect
answers whether DROP TABLE is inline and transactional and returns its statement
chain. Implementations are composed only by backends that answer this point.
"""

from typing import Protocol, runtime_checkable

from ..definitions import DropTableRequest, DropTableSuggestion


@runtime_checkable
class DropTableSuggestionSupport(Protocol):
    """The dialect's suggested statement chain for a DROP TABLE declaration."""

    def suggest_drop_table(self, request: "DropTableRequest") -> DropTableSuggestion:
        """Answer with a statement chain and the inline/transactional facts."""
        ...  # pragma: no cover


__all__ = ["DropTableSuggestionSupport"]
