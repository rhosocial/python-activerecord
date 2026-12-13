# src/rhosocial/activerecord/backend/suggestion/definitions/alter_table_options_suggestion.py
"""AlterTableOptionsSuggestion -- the value for the ``table_options`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterTableOptionsSuggestion"]


@dataclass(frozen=True)
class AlterTableOptionsSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``table_options`` operation (changes table options)."""
