# src/rhosocial/activerecord/backend/suggestion/upsert_resolution.py
"""Resolve the upsert suggestion, keeping the structural skip distinct.

A dialect that does not implement the protocol gets ``implemented=False``.
For this suggestion that is equivalent to a refusal: the caller must not
execute a conflict clause the dialect never answered for.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .definitions.upsert import UpsertRequest, UpsertSuggestion
from .protocols.upsert_suggestion import UpsertSuggestionSupport


@dataclass(frozen=True)
class UpsertResolution:
    """A dialect's upsert answer, or the fact that it has no decision point."""

    implemented: bool
    answer: Optional[UpsertSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution must carry an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("an unimplemented resolution carries no answer")


def resolve_upsert(dialect: Any, request: UpsertRequest) -> UpsertResolution:
    """Consume the upsert suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, UpsertSuggestionSupport):
        return UpsertResolution(implemented=False)
    answer = dialect.suggest_upsert(request)
    if not isinstance(answer, UpsertSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_upsert with "
            f"{UpsertSuggestion.__name__}, got {type(answer).__name__}"
        )
    return UpsertResolution(implemented=True, answer=answer)


__all__ = ["UpsertResolution", "resolve_upsert"]
