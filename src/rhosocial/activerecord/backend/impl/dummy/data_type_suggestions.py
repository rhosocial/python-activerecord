# src/rhosocial/activerecord/backend/impl/dummy/data_type_suggestions.py
"""Backward-compatible re-export.

Moved to :mod:`rhosocial.activerecord.backend.impl.dummy.suggestion.data_type_suggestions`
(fixed suggestion namespace). This shim is kept for one migration cycle only.
"""

from .suggestion.data_type_suggestions import (
    DUMMY_DATA_TYPE_SUGGESTIONS,
    DummyDataTypeSuggestionsMixin,
)

__all__ = ["DUMMY_DATA_TYPE_SUGGESTIONS", "DummyDataTypeSuggestionsMixin"]