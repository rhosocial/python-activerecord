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
from .generated_key_suggestion import DummyGeneratedKeySuggestionMixin
from .dml_returning_suggestion import DummyDMLReturningSuggestionMixin
from .upsert_suggestion import DummyUpsertSuggestionMixin
from .function_suggestion import DummyFunctionsSuggestionMixin
from .partition_scheme_change_suggestion import DummyPartitionSchemeChangeSuggestionMixin
from .general_suggestions import DummyCreateTableLayoutSuggestionMixin
from .string_concatenation_suggestion import DummyStringConcatenationSuggestionMixin
from .batch_limits_suggestion import DummyBatchLimitsSuggestionMixin
from .explain_format_suggestion import DummyExplainFormatSuggestionMixin
from .create_table_suggestion import DummyCreateTableSuggestionMixin
from .drop_table_suggestion import DummyDropTableSuggestionMixin
from .partition_table_drop_suggestion import DummyPartitionTableDropSuggestionMixin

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
    "DummyStringConcatenationSuggestionMixin",
    "DummyExplainFormatSuggestionMixin",
    "DummyGeneratedKeySuggestionMixin",
    "DummyDMLReturningSuggestionMixin",
    "DummyUpsertSuggestionMixin",
    "DummyFunctionsSuggestionMixin",
    "DummyCreateTableSuggestionMixin",
    "DummyDropTableSuggestionMixin",
    "DummyPartitionTableDropSuggestionMixin",
    "DummyPartitionSchemeChangeSuggestionMixin",
    "DummyBatchLimitsSuggestionMixin",
]
