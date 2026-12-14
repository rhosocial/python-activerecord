# src/rhosocial/activerecord/backend/suggestion/table_options_resolution.py
"""Resolve a CREATE TABLE option request to its protocol and answer.

A dialect that does not implement a protocol gets ``implemented=False`` -- a
structural skip, not an ``absent`` value: the decision point does not exist for
this backend.
"""

from __future__ import annotations

from typing import Any

from .definitions.create_table_layout import (
    CreateTableLayoutRequest,
    CreateTableLayoutResolution,
    CreateTableLayoutSuggestion,
)
from .definitions.table_options import (
    StorageEngineRequest,
    StorageEngineResolution,
    StorageEngineSuggestion,
    TextEncodingRequest,
    TextEncodingResolution,
    TextEncodingSuggestion,
)
from .protocols.create_table_layout_suggestion import CreateTableLayoutSuggestionSupport
from .protocols.storage_engine_suggestion import StorageEngineSuggestionSupport
from .protocols.text_encoding_suggestion import TextEncodingSuggestionSupport


def resolve_create_table_layout_suggestion(
    dialect: Any, request: CreateTableLayoutRequest
) -> CreateTableLayoutResolution:
    """Consume the layout suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, CreateTableLayoutSuggestionSupport):
        return CreateTableLayoutResolution(implemented=False)
    answer = dialect.suggest_create_table_layout(request)
    if not isinstance(answer, CreateTableLayoutSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_create_table_layout with "
            f"{CreateTableLayoutSuggestion.__name__}, got {type(answer).__name__}"
        )
    return CreateTableLayoutResolution(implemented=True, answer=answer)


def resolve_storage_engine_suggestion(
    dialect: Any, request: StorageEngineRequest
) -> StorageEngineResolution:
    """Consume the storage-engine suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, StorageEngineSuggestionSupport):
        return StorageEngineResolution(implemented=False)
    answer = dialect.suggest_storage_engine(request)
    if not isinstance(answer, StorageEngineSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_storage_engine with "
            f"{StorageEngineSuggestion.__name__}, got {type(answer).__name__}"
        )
    return StorageEngineResolution(implemented=True, answer=answer)


def resolve_text_encoding_suggestion(
    dialect: Any, request: TextEncodingRequest
) -> TextEncodingResolution:
    """Consume the text-encoding suggestion, keeping the structural skip distinct."""
    if not isinstance(dialect, TextEncodingSuggestionSupport):
        return TextEncodingResolution(implemented=False)
    answer = dialect.suggest_text_encoding(request)
    if not isinstance(answer, TextEncodingSuggestion):
        raise TypeError(
            f"{type(dialect).__name__} must answer suggest_text_encoding with "
            f"{TextEncodingSuggestion.__name__}, got {type(answer).__name__}"
        )
    return TextEncodingResolution(implemented=True, answer=answer)


__all__ = [
    "resolve_create_table_layout_suggestion",
    "resolve_storage_engine_suggestion",
    "resolve_text_encoding_suggestion",
]
