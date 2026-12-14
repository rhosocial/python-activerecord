# src/rhosocial/activerecord/backend/suggestion/efficiency_resolution.py
"""Resolve the concatenation, batch-limit and isolation-level suggestions.

A dialect that does not implement a protocol gets ``implemented=False`` -- a
structural skip, not an ``absent`` value.
"""

from __future__ import annotations

from typing import Any

from .definitions.batch_limits import (
    BatchLimitsRequest,
    BatchLimitsResolution,
    BatchLimitsSuggestion,
)
from .definitions.isolation_levels import (
    IsolationLevelsRequest,
    IsolationLevelsResolution,
    IsolationLevelsSuggestion,
)
from .definitions.string_concatenation import (
    StringConcatenationRequest,
    StringConcatenationResolution,
    StringConcatenationSuggestion,
)
from .protocols.batch_limits_suggestion import BatchLimitsSuggestionSupport
from .protocols.isolation_levels_suggestion import IsolationLevelsSuggestionSupport
from .protocols.string_concatenation_suggestion import StringConcatenationSuggestionSupport


def resolve_string_concatenation(
    dialect: Any, request: StringConcatenationRequest
) -> StringConcatenationResolution:
    """Consume the concatenation suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, StringConcatenationSuggestionSupport):
        return StringConcatenationResolution(implemented=False)
    answer = dialect.suggest_string_concatenation(request)
    if not isinstance(answer, StringConcatenationSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_string_concatenation with "
            f"{StringConcatenationSuggestion.__name__}, got {type(answer).__name__}"
        )
    return StringConcatenationResolution(implemented=True, answer=answer)


def resolve_batch_limits(
    dialect: Any, request: BatchLimitsRequest
) -> BatchLimitsResolution:
    """Consume the batch-limit suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, BatchLimitsSuggestionSupport):
        return BatchLimitsResolution(implemented=False)
    answer = dialect.suggest_batch_limits(request)
    if not isinstance(answer, BatchLimitsSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_batch_limits with "
            f"{BatchLimitsSuggestion.__name__}, got {type(answer).__name__}"
        )
    return BatchLimitsResolution(implemented=True, answer=answer)


def resolve_isolation_levels(
    dialect: Any, request: IsolationLevelsRequest
) -> IsolationLevelsResolution:
    """Consume the isolation suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, IsolationLevelsSuggestionSupport):
        return IsolationLevelsResolution(implemented=False)
    answer = dialect.suggest_isolation_levels(request)
    if not isinstance(answer, IsolationLevelsSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_isolation_levels with "
            f"{IsolationLevelsSuggestion.__name__}, got {type(answer).__name__}"
        )
    return IsolationLevelsResolution(implemented=True, answer=answer)


__all__ = [
    "resolve_batch_limits",
    "resolve_isolation_levels",
    "resolve_string_concatenation",
]
