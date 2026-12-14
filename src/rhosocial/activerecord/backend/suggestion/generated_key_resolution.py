# src/rhosocial/activerecord/backend/suggestion/generated_key_resolution.py
"""Resolve a generated-key request to its protocol and answer.

A dialect that does not implement the protocol gets ``implemented=False`` -- a
structural skip, not an ``absent`` value.
"""

from __future__ import annotations

from typing import Any

from .definitions.generated_key import (
    GeneratedKeyRequest,
    GeneratedKeyResolution,
    GeneratedKeySuggestion,
)
from .protocols.generated_key_suggestion import GeneratedKeySuggestionSupport


def resolve_generated_key_suggestion(
    dialect: Any, request: GeneratedKeyRequest
) -> GeneratedKeyResolution:
    """Consume the generated-key suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, GeneratedKeySuggestionSupport):
        return GeneratedKeyResolution(implemented=False)
    answer = dialect.suggest_generated_key(request)
    if not isinstance(answer, GeneratedKeySuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_generated_key with "
            f"{GeneratedKeySuggestion.__name__}, got {type(answer).__name__}"
        )
    return GeneratedKeyResolution(implemented=True, answer=answer)


__all__ = ["resolve_generated_key_suggestion"]
