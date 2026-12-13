# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/data_adapter_suggestion.py
"""SQLite's adapter-suggestion answer: the portable baseline plus TEXT carryings.

SQLite merges its own pairs (the neutral families it stores as TEXT) over the
framework defaults; the merge is memoised on the backend instance. The answer
lives in the fixed suggestion namespace; the backend mixin inherits it.
"""
from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions
from rhosocial.activerecord.backend.suggestion.definitions import DataAdapterSuggestion

__all__ = ["SQLiteDataAdapterSuggestionMixin"]


class SQLiteDataAdapterSuggestionMixin:
    """SQLite's data-adapter suggestion: defaults plus its own TEXT carryings."""

    def suggest_data_adapters(self) -> DataAdapterSuggestion:
        """Provides default type adapter suggestions for SQLite.

        The framework defaults are the base; SQLite merges its own pairs
        (the neutral families it stores as TEXT) on top of them.
        """
        # Imported lazily: ``get_type_mappings`` lives with the backend module
        # that owns SQLite's adapter registry wiring, and a module-level import
        # would close an import cycle through ``sqlite.backend``.
        from ..backend.common import get_type_mappings

        if self._default_suggestions_cache is not None:
            # A fresh outer dict per call: the cache is the backend's own
            # answer, and a caller editing what it was handed must not edit it.
            return DataAdapterSuggestion(table=dict(self._default_suggestions_cache))

        overrides = list(PORTABLE_TYPE_MAPPINGS) + get_type_mappings()
        suggestions = merge_adapter_suggestions({}, overrides, self.adapter_registry)
        for py_type, (adapter, db_type) in suggestions.items():
            if adapter is None:
                self.logger.debug(f"No adapter found for ({py_type.__name__}, {db_type.__name__}).")

        self._default_suggestions_cache = suggestions
        return DataAdapterSuggestion(table=suggestions)
