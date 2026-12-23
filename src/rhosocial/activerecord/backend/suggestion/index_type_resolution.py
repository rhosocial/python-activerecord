# src/rhosocial/activerecord/backend/suggestion/index_type_resolution.py
"""Resolve an index-type request to its protocol and answer.

A dialect that does not implement the protocol gets ``implemented=False`` -- a
structural skip, not an ``absent`` value.
"""

from __future__ import annotations

from typing import Any

from .definitions.index_type import IndexTypeRequest, IndexTypeResolution, IndexTypeSuggestion
from .protocols.index_suggestion import IndexTypeSuggestionSupport


def resolve_index_types(
    dialect: Any, request: IndexTypeRequest
) -> IndexTypeResolution:
    """Consume the index-type suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, IndexTypeSuggestionSupport):
        return IndexTypeResolution(implemented=False)
    answer = dialect.suggest_index_types(request)
    if not isinstance(answer, IndexTypeSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_index_types with "
            f"{IndexTypeSuggestion.__name__}, got {type(answer).__name__}"
        )
    return IndexTypeResolution(implemented=True, answer=answer)


__all__ = ["resolve_index_types"]
