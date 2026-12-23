# src/rhosocial/activerecord/backend/suggestion/definitions/alter_comment_suggestion.py
"""AlterCommentSuggestion -- the value for the ``comment`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterCommentSuggestion"]


@dataclass(frozen=True)
class AlterCommentSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``comment`` operation (changes or clears a comment)."""
