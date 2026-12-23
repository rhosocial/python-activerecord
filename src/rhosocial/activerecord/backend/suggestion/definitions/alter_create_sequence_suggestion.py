# src/rhosocial/activerecord/backend/suggestion/definitions/alter_create_sequence_suggestion.py
"""AlterCreateSequenceSuggestion -- the value for the ``create_sequence`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterCreateSequenceSuggestion"]


@dataclass(frozen=True)
class AlterCreateSequenceSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``create_sequence`` operation (creates a sequence)."""
