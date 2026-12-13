# src/rhosocial/activerecord/backend/suggestion/definitions/alter_modify_column_suggestion.py
"""AlterModifyColumnSuggestion -- the value for the ``modify_column`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterModifyColumnSuggestion"]


@dataclass(frozen=True)
class AlterModifyColumnSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``modify_column`` operation (changes a column's declaration in place)."""
