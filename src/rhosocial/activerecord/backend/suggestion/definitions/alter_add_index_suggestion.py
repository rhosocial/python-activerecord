# src/rhosocial/activerecord/backend/suggestion/definitions/alter_add_index_suggestion.py
"""AlterAddIndexSuggestion -- the value for the ``add_index`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterAddIndexSuggestion"]


@dataclass(frozen=True)
class AlterAddIndexSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``add_index`` operation (creates an index)."""
