# src/rhosocial/activerecord/backend/suggestion/definitions/alter_reorder_column_suggestion.py
"""AlterReorderColumnSuggestion -- the value for the ``reorder_column`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterReorderColumnSuggestion"]


@dataclass(frozen=True)
class AlterReorderColumnSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``reorder_column`` operation (moves a column to a typed position)."""
