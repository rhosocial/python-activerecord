# src/rhosocial/activerecord/backend/impl/dummy/general_suggestions.py
"""Backward-compatible re-export.

Moved to :mod:`rhosocial.activerecord.backend.impl.dummy.suggestion.general_suggestions`
(fixed suggestion namespace). This shim is kept for one migration cycle only.
"""

from .suggestion.general_suggestions import (
    DummyCreateTableLayoutSuggestionMixin,
    DummyStringConcatenationSuggestionMixin,
)

__all__ = [
    "DummyCreateTableLayoutSuggestionMixin",
    "DummyStringConcatenationSuggestionMixin",
]
