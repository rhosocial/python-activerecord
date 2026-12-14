# src/rhosocial/activerecord/backend/suggestion/explain_format_resolution.py
"""Resolve one EXPLAIN-format request to its suggestion protocol and answer.

A dialect that does not implement the protocol gets ``implemented=False`` -- a
structural skip, not an ``absent`` value: the decision point does not exist for
this backend. When the protocol is present, its typed answer is carried through
unchanged; the answer's own status/state vocabulary distinguishes a chosen
format, the dialect's default spelling and a refusal with alternatives.
"""

from __future__ import annotations

from typing import Any

from .definitions import (
    ExplainFormatRequest,
    ExplainFormatResolution,
    ExplainFormatSuggestion,
)
from .protocols import ExplainFormatSuggestionSupport


def resolve_explain_format_suggestion(
    dialect: Any, request: ExplainFormatRequest
) -> ExplainFormatResolution:
    """Consume the EXPLAIN-format suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, ExplainFormatSuggestionSupport):
        return ExplainFormatResolution(implemented=False)
    answer = dialect.suggest_explain_format(request)
    if not isinstance(answer, ExplainFormatSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_explain_format with "
            f"{ExplainFormatSuggestion.__name__}, got {type(answer).__name__}"
        )
    return ExplainFormatResolution(implemented=True, answer=answer)


__all__ = ["resolve_explain_format_suggestion"]
