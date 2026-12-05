# src/rhosocial/activerecord/backend/partition_state.py
"""Value-side state vocabulary for consumed partition suggestions.

The structural "no protocol" state belongs to the resolution layer, never to a
suggestion value (rule SUG-02). This enum therefore declares only the three states
a value may itself carry; the resolver reports the fourth as a plain string.
"""

from enum import Enum


class PartitionSuggestionState(str, Enum):
    """The states a suggestion value itself can be in."""

    __str__ = str.__str__

    ACTIONS = "actions"
    UNSUPPORTED = "unsupported"
    NO_ACTION = "no-action"


__all__ = ["PartitionSuggestionState"]
