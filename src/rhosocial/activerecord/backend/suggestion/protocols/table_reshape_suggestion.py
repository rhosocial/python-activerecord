# src/rhosocial/activerecord/backend/suggestion/protocols/table_reshape_suggestion.py
"""Table-reshape protocols: route, swap and data copy.

Each protocol answers one decision point.  A satisfying answer carries the
expressions the backend claims are executable; the ActiveRecord layer only
orders and applies them.  A protocol is either implemented or structurally
absent -- there is no third state.
"""

from typing import Protocol, runtime_checkable

from ..definitions import (
    DataCopyRequest,
    DataCopySuggestion,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapRequest,
    TableSwapSuggestion,
)

__all__ = [
    "DataCopySuggestionSupport",
    "TableReshapeSuggestionSupport",
    "TableSwapSuggestionSupport",
]


@runtime_checkable
class TableReshapeSuggestionSupport(Protocol):
    """Answer how a backend reshapes, splits or merges a table."""

    def suggest_table_reshape(
        self, request: "TableReshapeRequest"
    ) -> TableReshapeSuggestion:
        """Answer with a complete phase payload, or an explicit refusal."""
        ...  # pragma: no cover


@runtime_checkable
class TableSwapSuggestionSupport(Protocol):
    """Answer how a staging table becomes visible under its final name.

    The request covers both forms: replacing an existing table (with a backup
    name) and publishing a new target (split branch or merged table) that has
    no old table to back up.
    """

    def suggest_table_swap(self, request: "TableSwapRequest") -> TableSwapSuggestion:
        """Answer with the exact swap statements and the window they open."""
        ...  # pragma: no cover


@runtime_checkable
class DataCopySuggestionSupport(Protocol):
    """Answer how a backend copies rows from the source to the target."""

    def suggest_data_copy(self, request: "DataCopyRequest") -> DataCopySuggestion:
        """Answer with the copy route, batch limits and validation."""
        ...  # pragma: no cover
