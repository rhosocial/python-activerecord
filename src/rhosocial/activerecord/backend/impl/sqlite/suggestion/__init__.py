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
from .generated_value_suggestion import SQLiteGeneratedValueSuggestionMixin
from .generated_key_suggestion import SQLiteGeneratedKeySuggestionMixin
from .dml_returning_suggestion import SQLiteDMLReturningSuggestionMixin
from .partition_add_suggestion import SQLitePartitionAddSuggestionMixin
from .partition_build_suggestion import SQLitePartitionBuildSuggestionMixin
from .partition_drop_suggestion import SQLitePartitionDropSuggestionMixin
from .partition_merge_suggestion import SQLitePartitionMergeSuggestionMixin
from .partition_retention_suggestion import SQLitePartitionRetentionSuggestionMixin
from .partition_split_suggestion import SQLitePartitionSplitSuggestionMixin
from .partition_table_alter_suggestion import SQLitePartitionTableAlterSuggestionMixin
from .partition_table_drop_suggestion import SQLitePartitionTableDropSuggestionMixin
from .partition_scheme_change_suggestion import SQLitePartitionSchemeChangeSuggestionMixin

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
    "SQLiteGeneratedValueSuggestionMixin",
    "SQLiteGeneratedKeySuggestionMixin",
    "SQLiteDMLReturningSuggestionMixin",
    "SQLitePartitionAddSuggestionMixin",
    "SQLitePartitionBuildSuggestionMixin",
    "SQLitePartitionDropSuggestionMixin",
    "SQLitePartitionMergeSuggestionMixin",
    "SQLitePartitionRetentionSuggestionMixin",
    "SQLitePartitionSplitSuggestionMixin",
    "SQLitePartitionTableAlterSuggestionMixin",
    "SQLitePartitionTableDropSuggestionMixin",
    "SQLitePartitionSchemeChangeSuggestionMixin",
]
