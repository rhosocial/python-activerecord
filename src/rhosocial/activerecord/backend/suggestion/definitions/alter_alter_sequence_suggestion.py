# src/rhosocial/activerecord/backend/suggestion/definitions/alter_alter_sequence_suggestion.py
"""AlterAlterSequenceSuggestion -- the value for the ``alter_sequence`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterAlterSequenceSuggestion"]


@dataclass(frozen=True)
class AlterAlterSequenceSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``alter_sequence`` operation (changes a sequence in place)."""
