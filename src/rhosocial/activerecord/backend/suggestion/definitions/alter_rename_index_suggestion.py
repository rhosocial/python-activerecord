# src/rhosocial/activerecord/backend/suggestion/definitions/alter_rename_index_suggestion.py
"""AlterRenameIndexSuggestion -- the value for the ``rename_index`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterRenameIndexSuggestion"]


@dataclass(frozen=True)
class AlterRenameIndexSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``rename_index`` operation (renames an index)."""
