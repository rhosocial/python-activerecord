# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/__init__.py
"""SQLite backend-suggestion implementations."""

from .data_type_suggestions import SQLiteDataTypeSuggestionsMixin
from .data_type_suggestion import SQLiteDataTypeSuggestionMixin
from .specific_data_type_suggestion import SQLiteSpecificDataTypeSuggestionMixin
from .index_suggestion import SQLiteIndexSuggestionMixin
from .column_type_suggestion import SQLiteColumnTypeSuggestionMixin
from .specific_column_type_suggestion import SQLiteSpecificColumnTypeSuggestionMixin
from .substitute_type_suggestion import SQLiteSubstituteTypeSuggestionMixin
from .function_suggestion import SQLiteFunctionSuggestionMixin
from .data_adapter_suggestion import SQLiteDataAdapterSuggestionMixin
from .specific_data_adapter_suggestion import SQLiteSpecificDataAdapterSuggestionMixin
from .generated_key_suggestion import SQLiteGeneratedKeySuggestionMixin
from .dml_returning_suggestion import SQLiteDMLReturningSuggestionMixin
from .upsert_suggestion import SQLiteUpsertSuggestionMixin
from .batch_limits_suggestion import SQLiteBatchLimitsSuggestionMixin
from .string_concatenation_suggestion import SQLiteStringConcatenationSuggestionMixin
from .partition_scheme_change_suggestion import SQLitePartitionSchemeChangeSuggestionMixin
from .create_table_suggestion import SQLiteCreateTableSuggestionMixin
from .drop_table_suggestion import SQLiteDropTableSuggestionMixin
from .table_reshape_suggestion import SQLiteTableReshapeSuggestionMixin
from .partition_table_drop_suggestion import SQLitePartitionTableDropSuggestionMixin

__all__ = [
    "SQLiteDataTypeSuggestionsMixin",
    "SQLiteDataTypeSuggestionMixin",
    "SQLiteSpecificDataTypeSuggestionMixin",
    "SQLiteIndexSuggestionMixin",
    "SQLiteColumnTypeSuggestionMixin",
    "SQLiteSpecificColumnTypeSuggestionMixin",
    "SQLiteSubstituteTypeSuggestionMixin",
    "SQLiteFunctionSuggestionMixin",
    "SQLiteDataAdapterSuggestionMixin",
    "SQLiteSpecificDataAdapterSuggestionMixin",
    "SQLiteGeneratedKeySuggestionMixin",
    "SQLiteDMLReturningSuggestionMixin",
    "SQLiteUpsertSuggestionMixin",
    "SQLiteBatchLimitsSuggestionMixin",
    "SQLiteStringConcatenationSuggestionMixin",
    "SQLiteCreateTableSuggestionMixin",
    "SQLiteDropTableSuggestionMixin",
    "SQLiteTableReshapeSuggestionMixin",
    "SQLitePartitionTableDropSuggestionMixin",
    "SQLitePartitionSchemeChangeSuggestionMixin",
]
