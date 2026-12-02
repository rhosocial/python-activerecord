# src/rhosocial/activerecord/backend/impl/dummy/suggestion/__init__.py
"""Dummy backend-suggestion implementations."""

from .data_type_suggestions import DummyDataTypeSuggestionsMixin
from .index_suggestion import DummyIndexSuggestionMixin
from .column_type_suggestion import DummyColumnTypeSuggestionMixin
from .generated_value_suggestion import DummyGeneratedValueSuggestionMixin
from .function_suggestion import DummyFunctionsSuggestionMixin
from .partition_suggestion import (
    DummyPartitionAddSuggestionMixin,
    DummyPartitionBuildSuggestionMixin,
    DummyPartitionDropSuggestionMixin,
    DummyPartitionMergeSuggestionMixin,
    DummyPartitionRetentionSuggestionMixin,
    DummyPartitionSplitSuggestionMixin,
    DummyPartitionTableAlterSuggestionMixin,
    DummyPartitionTableDropSuggestionMixin,
)
from .general_suggestions import (
    DummyCreateTableLayoutSuggestionMixin,
    DummyJSONSuggestionMixin,
    DummyStringConcatenationSuggestionMixin,
    DummyUpsertSuggestionMixin,
)

__all__ = [
    "DummyDataTypeSuggestionsMixin",
    "DummyIndexSuggestionMixin",
    "DummyCreateTableLayoutSuggestionMixin",
    "DummyJSONSuggestionMixin",
    "DummyStringConcatenationSuggestionMixin",
    "DummyUpsertSuggestionMixin",
    "DummyGeneratedValueSuggestionMixin",
    "DummyFunctionsSuggestionMixin",
    "DummyPartitionAddSuggestionMixin",
    "DummyPartitionBuildSuggestionMixin",
    "DummyPartitionDropSuggestionMixin",
    "DummyPartitionMergeSuggestionMixin",
    "DummyPartitionRetentionSuggestionMixin",
    "DummyPartitionSplitSuggestionMixin",
    "DummyPartitionTableAlterSuggestionMixin",
    "DummyPartitionTableDropSuggestionMixin",
]