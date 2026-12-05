# src/rhosocial/activerecord/backend/suggestion/protocols/isolation_levels_suggestion.py
"""A backend's supported transaction isolation levels."""

from typing import Protocol, runtime_checkable

from ..definitions.isolation_levels import IsolationLevelsSuggestion


@runtime_checkable
class IsolationLevelsSuggestionSupport(Protocol):
    """The isolation levels this backend can request, as one value."""

    def suggest_isolation_levels(self) -> IsolationLevelsSuggestion:
        """Answer the supported set; the empty set means none is requestable."""
        ...  # pragma: no cover


__all__ = ["IsolationLevelsSuggestionSupport"]
