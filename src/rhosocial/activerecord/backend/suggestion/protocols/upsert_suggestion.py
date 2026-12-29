# src/rhosocial/activerecord/backend/suggestion/protocols/upsert_suggestion.py
"""UpsertSuggestionSupport -- how an INSERT handles an existing row.

A backend suggestion, not a capability: ``supports_on_conflict_*`` answers
whether the clause can express each part, while this answers which mechanism
the caller should use -- or that the intent cannot be honoured here. The
method takes one frozen request so every dialect answers the same question
with the same signature.
"""

from typing import Protocol, runtime_checkable

from ..definitions.upsert import UpsertRequest, UpsertSuggestion


@runtime_checkable
class UpsertSuggestionSupport(Protocol):
    """A dialect's plan for an INSERT that may conflict with an existing row."""

    def suggest_upsert(self, request: UpsertRequest) -> UpsertSuggestion:
        """Answer how the conflict is handled, or refuse the intent."""
        ...  # pragma: no cover


__all__ = ["UpsertSuggestionSupport"]
