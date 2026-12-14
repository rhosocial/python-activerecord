# src/rhosocial/activerecord/backend/impl/dummy/suggestion/data_type_suggestion.py
"""The dummy dialect's **suggested data types**: core's portable baseline.

This is the DDL half of the dummy's type answer. The table itself is data and
stays in the plural compatibility module (``data_type_suggestions``); it is
read lazily inside the method so this module never imports that module at
import time.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    DataTypeEntry,
    DataTypeRequest,
    DataTypeSuggestion,
    data_type_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)

__all__ = ["DummyDataTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_TYPE_REQUEST = DataTypeRequest()

class DummyDataTypeSuggestionMixin:
    """The dialect-less baseline data-type suggestion, for tests to read."""

    def suggest_data_types(
        self, request: DataTypeRequest = _DEFAULT_DATA_TYPE_REQUEST
    ) -> DataTypeSuggestion:
        from .data_type_suggestions import DUMMY_DATA_TYPE_SUGGESTIONS

        entries = {
            python_type: DataTypeEntry.valued(data_type)
            for python_type, data_type in DUMMY_DATA_TYPE_SUGGESTIONS.items()
            if data_type is not None
        }
        reports = type_property_reports(request.requested, request.requested)
        return data_type_answer(entries, request, DataTypeSuggestion, reports)
