# src/rhosocial/activerecord/backend/suggestion/definitions/alter_add_primary_key_suggestion.py
"""AlterAddPrimaryKeySuggestion -- the value for the ``add_primary_key`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterAddPrimaryKeySuggestion"]


@dataclass(frozen=True)
class AlterAddPrimaryKeySuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``add_primary_key`` operation (adds the primary key)."""
