# src/rhosocial/activerecord/backend/impl/dummy/suggestion/data_adapter_suggestion.py
"""Dummy's adapter-suggestion answer: the portable baseline, nothing extra."""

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

__all__ = ["DummyDataAdapterSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_ADAPTER_REQUEST = DataAdapterRequest()

class DummyDataAdapterSuggestionMixin:
    """Dummy reuses the portable baseline resolved through its registry."""

    def suggest_data_adapters(
        self, request: DataAdapterRequest = _DEFAULT_DATA_ADAPTER_REQUEST
    ) -> DataAdapterSuggestion:
        """Dummy reuses the portable baseline resolved through its registry."""
        from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
        from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions

        merged = merge_adapter_suggestions({}, PORTABLE_TYPE_MAPPINGS, self.adapter_registry)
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
