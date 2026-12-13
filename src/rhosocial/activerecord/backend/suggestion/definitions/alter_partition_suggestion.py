# src/rhosocial/activerecord/backend/suggestion/definitions/alter_partition_suggestion.py
"""AlterPartitionSuggestion -- the value for the ``partition`` ALTER operation.

One operation, one value class.  The shape is shared by every ALTER operation
(:class:`AlterSuggestionBase`): ``steps`` is the backend's ordered plan,
``statements`` is derived from it, and ``alternatives`` / ``fallbacks`` /
``reason`` explain a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alter_table import AlterSuggestionBase

__all__ = ["AlterPartitionSuggestion"]


@dataclass(frozen=True)
class AlterPartitionSuggestion(AlterSuggestionBase):
    """The answer a dialect gives for the ``partition`` operation (maintains the table's partitioning)."""
