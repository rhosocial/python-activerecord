# src/rhosocial/activerecord/backend/impl/dummy/suggestion/generated_key_suggestion.py
"""Dummy declines a generated key: the portable baseline stays plain."""

from rhosocial.activerecord.backend.suggestion.definitions import (
    GeneratedKeyAction,
    GeneratedKeyOrigin,
    GeneratedKeyRequest,
    GeneratedKeySuggestion,
    GeneratedMechanism,
)

__all__ = ["DummyGeneratedKeySuggestionMixin"]


class DummyGeneratedKeySuggestionMixin:
    """Dummy declines every generated-key mechanism (it renders no real DDL)."""

    def suggest_generated_key(
        self, request: GeneratedKeyRequest
    ) -> GeneratedKeySuggestion:
        """Answer ``no-action``; a declared identity still fails in the deriver."""
        return GeneratedKeySuggestion(
            mechanism=GeneratedMechanism.NONE,
            origin=GeneratedKeyOrigin.ABSENT,
            action=GeneratedKeyAction.NO_ACTION,
            storage_type=request.default_type,
            reason="the dummy dialect renders no real DDL and assigns no keys",
        )
