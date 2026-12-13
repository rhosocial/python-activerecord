# src/rhosocial/activerecord/backend/impl/dummy/suggestion/data_type_suggestion.py
"""The dummy dialect's **suggested data types**: core's portable baseline.

This is the DDL half of the dummy's type answer. The table itself is data and
stays in the plural compatibility module (``data_type_suggestions``); it is
read lazily inside the method so this module never imports that module at
import time.
"""
from rhosocial.activerecord.backend.suggestion.definitions import DataTypeSuggestion

__all__ = ["DummyDataTypeSuggestionMixin"]


class DummyDataTypeSuggestionMixin:
    """The dialect-less baseline data-type suggestion, for tests to read."""

    def suggest_data_types(self) -> DataTypeSuggestion:
        from .data_type_suggestions import DUMMY_DATA_TYPE_SUGGESTIONS

        return DataTypeSuggestion(table=dict(DUMMY_DATA_TYPE_SUGGESTIONS))
