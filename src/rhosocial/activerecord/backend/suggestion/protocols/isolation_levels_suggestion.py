# src/rhosocial/activerecord/backend/suggestion/protocols/isolation_levels_suggestion.py
"""A backend's supported transaction isolation levels."""

from typing import Protocol, runtime_checkable

from ..definitions.isolation_levels import (
    IsolationLevelsRequest,
    IsolationLevelsSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_ISOLATION_LEVELS_REQUEST = IsolationLevelsRequest()

@runtime_checkable
class IsolationLevelsSuggestionSupport(Protocol):
    """The isolation levels this backend can request, as one value."""

    def suggest_isolation_levels(
        self, request: IsolationLevelsRequest = _DEFAULT_ISOLATION_LEVELS_REQUEST
    ) -> IsolationLevelsSuggestion:
        """Answer the supported set and the level a preference resolves to."""
        ...  # pragma: no cover


__all__ = ["IsolationLevelsSuggestionSupport"]
