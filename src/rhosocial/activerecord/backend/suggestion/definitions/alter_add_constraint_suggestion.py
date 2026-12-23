# src/rhosocial/activerecord/backend/suggestion/definitions/alter_add_constraint_suggestion.py
"""AlterAddConstraintSuggestion -- the value for the ``add_constraint`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterAddConstraintSuggestion"]


@dataclass(frozen=True)
class AlterAddConstraintSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``add_constraint`` operation (adds a table constraint)."""
