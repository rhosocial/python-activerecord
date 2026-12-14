# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/specific_data_adapter_suggestion.py
"""SQLite owns no adapter types beyond the portable baseline."""

from rhosocial.activerecord.backend.suggestion.definitions.data_adapters import (
    SpecificDataAdapterRequest,
    SpecificDataAdapterSuggestion,
    data_adapter_answer,
)

__all__ = ["SQLiteSpecificDataAdapterSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST = SpecificDataAdapterRequest()

class SQLiteSpecificDataAdapterSuggestionMixin:
    """The empty half of SQLite's adapter answer."""

    def suggest_specific_data_adapters(
        self, request: SpecificDataAdapterRequest = _DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST
    ) -> SpecificDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return data_adapter_answer({}, request, SpecificDataAdapterSuggestion)
