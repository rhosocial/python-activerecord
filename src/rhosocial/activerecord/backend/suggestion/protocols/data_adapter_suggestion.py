# src/rhosocial/activerecord/backend/suggestion/protocols/data_adapter_suggestion.py
"""DataAdapterSuggestionSupport -- the third leg of the type triad.

A bare field's Python value reaches the driver through a value adapter. The
backend answers which adapter (and driver target type) it suggests for each
Python type; core defines only the interface and supplies no default table.

Unlike the two SQL-structure tables (``suggest_data_types`` /
``suggest_column_types``, keyed by all framework-committed types), this
table is sparse: types a driver binds natively without conversion (``str``,
``int``, ``float``, ``bytes``) are absent, and their absence means "pass
through untouched". A present key that has no adapter is an explicit refusal
entry, never the same absence as native pass-through.
"""

from typing import Protocol, runtime_checkable

from ..definitions.data_adapters import (
    DataAdapterRequest,
    DataAdapterSuggestion,
    SpecificDataAdapterRequest,
    SpecificDataAdapterSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_ADAPTER_REQUEST = DataAdapterRequest()
_DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST = SpecificDataAdapterRequest()

@runtime_checkable
class DataAdapterSuggestionSupport(Protocol):
    """Adapter suggestions for a backend, keyed by Python value type."""

    def suggest_data_adapters(
        self, request: DataAdapterRequest = _DEFAULT_DATA_ADAPTER_REQUEST
    ) -> DataAdapterSuggestion:
        """Suggested ``(adapter, driver type)`` per Python type needing conversion.

        Return a fresh table. Keys are Python value types; a key absent from
        the table means the driver accepts that value natively.
        """
        ...  # pragma: no cover

    def suggest_specific_data_adapters(
        self, request: SpecificDataAdapterRequest = _DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST
    ) -> SpecificDataAdapterSuggestion:
        """Suggestions for this backend's own value types.

        Keys must be disjoint from the framework-modelled type list.
        """
        ...  # pragma: no cover
