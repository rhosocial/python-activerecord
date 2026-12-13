# src/rhosocial/activerecord/backend/suggestion/protocols/index_suggestion.py
"""IndexTypeSuggestionSupport -- the index types this backend offers.

The core declares only the protocol; each backend supplies its own answer.
Index *statement* forms are not a decision point: the expression layer already
renders CREATE/DROP INDEX per dialect, so suggesting a statement class would be
a second spelling surface. Suggestions are values, not SQL.
"""
from typing import Protocol, runtime_checkable

from ..definitions import IndexTypeSuggestion


@runtime_checkable
class IndexTypeSuggestionSupport(Protocol):
    """Answers which index types this backend offers."""

    def suggest_index_types(self) -> "IndexTypeSuggestion":
        """Index type names this backend offers, e.g. ``["BTREE"]``."""
        ...  # pragma: no cover


__all__ = ["IndexTypeSuggestionSupport"]
