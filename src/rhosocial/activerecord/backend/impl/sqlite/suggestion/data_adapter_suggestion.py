# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/data_adapter_suggestion.py
"""SQLite's adapter-suggestion answer: the portable baseline plus TEXT carryings.

SQLite merges its own pairs (the neutral families it stores as TEXT) over the
framework defaults; the merge is memoised on the backend instance. The answer
lives in the fixed suggestion namespace; the backend mixin inherits it.
"""

from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions
from rhosocial.activerecord.backend.suggestion.definitions.data_adapters import (
    DataAdapterEntry,
    DataAdapterRequest,
    DataAdapterSuggestion,
    data_adapter_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    TypeFallback,
    type_property_reports,
)

__all__ = ["SQLiteDataAdapterSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_ADAPTER_REQUEST = DataAdapterRequest()

class SQLiteDataAdapterSuggestionMixin:
    """SQLite's data-adapter suggestion: defaults plus its own TEXT carryings."""

    def suggest_data_adapters(
        self, request: DataAdapterRequest = _DEFAULT_DATA_ADAPTER_REQUEST
    ) -> DataAdapterSuggestion:
        """Provides default type adapter suggestions for SQLite.

        The framework defaults are the base; SQLite merges its own pairs
        (the neutral families it stores as TEXT) on top of them.
        """
        # Imported lazily: ``get_type_mappings`` lives with the backend module
        # that owns SQLite's adapter registry wiring, and a module-level import
        # would close an import cycle through ``sqlite.backend``.
        from ..backend.common import get_type_mappings

        if self._default_suggestions_cache is not None:
            merged = dict(self._default_suggestions_cache)
        else:
            overrides = list(PORTABLE_TYPE_MAPPINGS) + get_type_mappings()
            merged = merge_adapter_suggestions({}, overrides, self.adapter_registry)
            for py_type, (adapter, db_type) in merged.items():
                if adapter is None:
                    self.logger.debug(
                        f"No adapter found for ({py_type.__name__}, {db_type.__name__})."
                    )
            self._default_suggestions_cache = merged
        entries = {}
        for python_type, pair in merged.items():
            if pair is None or pair[0] is None:
                entries[python_type] = DataAdapterEntry.refused(
                    (TypeFallback.SUPPLY_DECLARATION, TypeFallback.NATIVE_PASSTHROUGH),
                    "no adapter is registered for this type; declare one with "
                    "UseAdapter or let the driver bind it natively",
                )
            else:
                entries[python_type] = DataAdapterEntry.valued(*pair)
        reports = type_property_reports(request.requested, request.requested)
        return data_adapter_answer(entries, request, DataAdapterSuggestion, reports)
