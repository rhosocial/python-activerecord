# src/rhosocial/activerecord/backend/impl/dummy/index_suggestion.py
"""Backward-compatible re-export.

Moved to :mod:`rhosocial.activerecord.backend.impl.dummy.suggestion.index_suggestion`
(fixed suggestion namespace). This shim is kept for one migration cycle only.
"""

from .suggestion.index_suggestion import DummyIndexSuggestionMixin

__all__ = ["DummyIndexSuggestionMixin"]