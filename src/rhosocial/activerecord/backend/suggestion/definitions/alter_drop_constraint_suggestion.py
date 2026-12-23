# src/rhosocial/activerecord/backend/suggestion/definitions/alter_drop_constraint_suggestion.py
"""AlterDropConstraintSuggestion -- the value for the ``drop_constraint`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterDropConstraintSuggestion"]


@dataclass(frozen=True)
class AlterDropConstraintSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``drop_constraint`` operation (drops a table constraint)."""
