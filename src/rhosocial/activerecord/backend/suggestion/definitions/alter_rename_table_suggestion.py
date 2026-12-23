# src/rhosocial/activerecord/backend/suggestion/definitions/alter_rename_table_suggestion.py
"""AlterRenameTableSuggestion -- the value for the ``rename_table`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterRenameTableSuggestion"]


@dataclass(frozen=True)
class AlterRenameTableSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``rename_table`` operation (renames the table)."""
