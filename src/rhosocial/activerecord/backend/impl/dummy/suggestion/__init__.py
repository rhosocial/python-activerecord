# src/rhosocial/activerecord/backend/impl/dummy/suggestion/__init__.py
"""Dummy backend-suggestion implementations."""

from .data_type_suggestions import DummyDataTypeSuggestionsMixin
from .data_type_suggestion import DummyDataTypeSuggestionMixin
from .specific_data_type_suggestion import DummySpecificDataTypeSuggestionMixin
from .index_suggestion import DummyIndexSuggestionMixin
from .column_type_suggestion import DummyColumnTypeSuggestionMixin
from .specific_column_type_suggestion import DummySpecificColumnTypeSuggestionMixin
from .substitute_type_suggestion import DummySubstituteTypeSuggestionMixin
from .data_adapter_suggestion import DummyDataAdapterSuggestionMixin
from .specific_data_adapter_suggestion import DummySpecificDataAdapterSuggestionMixin
from .generated_value_suggestion import DummyGeneratedValueSuggestionMixin
from .generated_key_suggestion import DummyGeneratedKeySuggestionMixin
from .dml_returning_suggestion import DummyDMLReturningSuggestionMixin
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
from .partition_scheme_change_suggestion import DummyPartitionSchemeChangeSuggestionMixin
from .general_suggestions import (
    DummyCreateTableLayoutSuggestionMixin,
    DummyJSONSuggestionMixin,
    DummyStringConcatenationSuggestionMixin,
    DummyUpsertSuggestionMixin,
)

__all__ = [
    "DummyDataTypeSuggestionsMixin",
    "DummyDataTypeSuggestionMixin",
    "DummySpecificDataTypeSuggestionMixin",
    "DummyIndexSuggestionMixin",
    "DummyColumnTypeSuggestionMixin",
    "DummySpecificColumnTypeSuggestionMixin",
    "DummySubstituteTypeSuggestionMixin",
    "DummyDataAdapterSuggestionMixin",
    "DummySpecificDataAdapterSuggestionMixin",
    "DummyCreateTableLayoutSuggestionMixin",
    "DummyJSONSuggestionMixin",
    "DummyStringConcatenationSuggestionMixin",
    "DummyUpsertSuggestionMixin",
    "DummyGeneratedValueSuggestionMixin",
    "DummyGeneratedKeySuggestionMixin",
    "DummyDMLReturningSuggestionMixin",
    "DummyFunctionsSuggestionMixin",
    "DummyPartitionAddSuggestionMixin",
    "DummyPartitionBuildSuggestionMixin",
    "DummyPartitionDropSuggestionMixin",
    "DummyPartitionMergeSuggestionMixin",
    "DummyPartitionRetentionSuggestionMixin",
    "DummyPartitionSplitSuggestionMixin",
    "DummyPartitionTableAlterSuggestionMixin",
    "DummyPartitionTableDropSuggestionMixin",
    "DummyPartitionSchemeChangeSuggestionMixin",
]
