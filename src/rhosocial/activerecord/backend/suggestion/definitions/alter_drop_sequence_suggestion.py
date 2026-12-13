# src/rhosocial/activerecord/backend/suggestion/definitions/alter_drop_sequence_suggestion.py
"""AlterDropSequenceSuggestion -- the value for the ``drop_sequence`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterDropSequenceSuggestion"]


@dataclass(frozen=True)
class AlterDropSequenceSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``drop_sequence`` operation (drops a sequence)."""
