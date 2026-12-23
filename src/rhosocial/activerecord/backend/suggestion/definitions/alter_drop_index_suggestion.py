# src/rhosocial/activerecord/backend/suggestion/definitions/alter_drop_index_suggestion.py
"""AlterDropIndexSuggestion -- the value for the ``drop_index`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterDropIndexSuggestion"]


@dataclass(frozen=True)
class AlterDropIndexSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``drop_index`` operation (drops an index)."""
