# src/rhosocial/activerecord/backend/suggestion/protocols/__init__.py
"""Suggestion protocols -- the second half of the dialect split.

Every ``*SuggestionSupport`` lives here; capability protocols
(``format_*`` / ``supports_*``) live in ``backend.dialect.protocols``.
Core declares only these interfaces and supplies no default implementation:
concrete backends implement them under ``backend.impl.<name>.suggestion``.
"""

from .batch_limits_suggestion import BatchLimitsSuggestionSupport
from .isolation_levels_suggestion import IsolationLevelsSuggestionSupport
from .column_reorder_suggestion import ColumnReorderSuggestionSupport
from .table_constraint_change_suggestion import TableConstraintChangeSuggestionSupport
from .table_index_change_suggestion import TableIndexChangeSuggestionSupport
from .partition_build_suggestion import PartitionBuildSuggestionSupport
from .partition_add_suggestion import PartitionAddSuggestionSupport
from .partition_drop_suggestion import PartitionDropSuggestionSupport
from .partition_truncate_suggestion import PartitionTruncateSuggestionSupport
from .partition_detach_suggestion import PartitionDetachSuggestionSupport
from .partition_attach_suggestion import PartitionAttachSuggestionSupport
from .partition_exchange_suggestion import PartitionExchangeSuggestionSupport
from .partition_split_suggestion import PartitionSplitSuggestionSupport
from .partition_merge_suggestion import PartitionMergeSuggestionSupport
from .partition_coalesce_suggestion import PartitionCoalesceSuggestionSupport
from .partition_remove_partitioning_suggestion import PartitionRemovePartitioningSuggestionSupport
from .partition_move_suggestion import PartitionMoveSuggestionSupport
from .partition_analyze_suggestion import PartitionAnalyzeSuggestionSupport
from .partition_check_suggestion import PartitionCheckSuggestionSupport
from .partition_optimize_suggestion import PartitionOptimizeSuggestionSupport
from .partition_rebuild_suggestion import PartitionRebuildSuggestionSupport
from .partition_repair_suggestion import PartitionRepairSuggestionSupport
from .partition_retention_suggestion import PartitionRetentionSuggestionSupport
from .partition_table_drop_suggestion import PartitionTableDropSuggestionSupport
from .partition_sub_add_suggestion import PartitionSubAddSuggestionSupport
from .partition_sub_drop_suggestion import PartitionSubDropSuggestionSupport
from .partition_sub_split_suggestion import PartitionSubSplitSuggestionSupport
from .partition_sub_merge_suggestion import PartitionSubMergeSuggestionSupport
from .partition_sub_move_suggestion import PartitionSubMoveSuggestionSupport
from .partition_sub_exchange_suggestion import PartitionSubExchangeSuggestionSupport
from .partition_sub_coalesce_suggestion import PartitionSubCoalesceSuggestionSupport
from .create_table_suggestion import CreateTableSuggestionSupport
from .drop_table_suggestion import DropTableSuggestionSupport
from .alter_table_suggestion import AlterTableSuggestionSupport
from .alter_add_column_suggestion import AlterAddColumnSuggestionSupport
from .alter_add_constraint_suggestion import AlterAddConstraintSuggestionSupport
from .alter_add_index_suggestion import AlterAddIndexSuggestionSupport
from .alter_add_primary_key_suggestion import AlterAddPrimaryKeySuggestionSupport
from .alter_alter_sequence_suggestion import AlterAlterSequenceSuggestionSupport
from .alter_comment_suggestion import AlterCommentSuggestionSupport
from .alter_create_sequence_suggestion import AlterCreateSequenceSuggestionSupport
from .alter_drop_column_suggestion import AlterDropColumnSuggestionSupport
from .alter_drop_constraint_suggestion import AlterDropConstraintSuggestionSupport
from .alter_drop_index_suggestion import AlterDropIndexSuggestionSupport
from .alter_drop_primary_key_suggestion import AlterDropPrimaryKeySuggestionSupport
from .alter_drop_sequence_suggestion import AlterDropSequenceSuggestionSupport
from .alter_modify_column_suggestion import AlterModifyColumnSuggestionSupport
from .alter_partition_suggestion import AlterPartitionSuggestionSupport
from .alter_rename_column_suggestion import AlterRenameColumnSuggestionSupport
from .alter_rename_constraint_suggestion import AlterRenameConstraintSuggestionSupport
from .alter_rename_index_suggestion import AlterRenameIndexSuggestionSupport
from .alter_rename_table_suggestion import AlterRenameTableSuggestionSupport
from .alter_reorder_column_suggestion import AlterReorderColumnSuggestionSupport
from .alter_table_options_suggestion import AlterTableOptionsSuggestionSupport
from .table_reshape_suggestion import (
    DataCopySuggestionSupport,
    TableReshapeSuggestionSupport,
    TableSwapSuggestionSupport,
)
from .partition_scheme_change_suggestion import PartitionSchemeChangeSuggestionSupport
from .column_type_suggestion import ColumnTypeSuggestionSupport
from .data_adapter_suggestion import DataAdapterSuggestionSupport
from .data_type_suggestion import DataTypeSuggestionSupport
from .index_suggestion import IndexTypeSuggestionSupport
from .generated_key_suggestion import GeneratedKeySuggestionSupport
from .dml_returning_suggestion import DMLReturningSuggestionSupport
from .string_concatenation_suggestion import StringConcatenationSuggestionSupport
from .create_table_layout_suggestion import CreateTableLayoutSuggestionSupport
from .function_suggestion import FunctionSuggestionSupport
from .text_encoding_suggestion import TextEncodingSuggestionSupport
from .storage_engine_suggestion import StorageEngineSuggestionSupport
from .explain_format_suggestion import ExplainFormatSuggestionSupport

__all__ = [
    "BatchLimitsSuggestionSupport",
    "IsolationLevelsSuggestionSupport",
    "ColumnReorderSuggestionSupport",
    "TableConstraintChangeSuggestionSupport",
    "TableIndexChangeSuggestionSupport",
    "PartitionBuildSuggestionSupport",
    "PartitionAddSuggestionSupport",
    "PartitionDropSuggestionSupport",
    "PartitionTruncateSuggestionSupport",
    "PartitionDetachSuggestionSupport",
    "PartitionAttachSuggestionSupport",
    "PartitionExchangeSuggestionSupport",
    "PartitionSplitSuggestionSupport",
    "PartitionMergeSuggestionSupport",
    "PartitionCoalesceSuggestionSupport",
    "PartitionRemovePartitioningSuggestionSupport",
    "PartitionMoveSuggestionSupport",
    "PartitionAnalyzeSuggestionSupport",
    "PartitionCheckSuggestionSupport",
    "PartitionOptimizeSuggestionSupport",
    "PartitionRebuildSuggestionSupport",
    "PartitionRepairSuggestionSupport",
    "PartitionRetentionSuggestionSupport",
    "PartitionTableDropSuggestionSupport",
    "PartitionBuildSuggestionSupport",
    "PartitionAddSuggestionSupport",
    "PartitionDropSuggestionSupport",
    "PartitionTruncateSuggestionSupport",
    "PartitionDetachSuggestionSupport",
    "PartitionAttachSuggestionSupport",
    "PartitionExchangeSuggestionSupport",
    "PartitionSplitSuggestionSupport",
    "PartitionMergeSuggestionSupport",
    "PartitionCoalesceSuggestionSupport",
    "PartitionRemovePartitioningSuggestionSupport",
    "PartitionMoveSuggestionSupport",
    "PartitionAnalyzeSuggestionSupport",
    "PartitionCheckSuggestionSupport",
    "PartitionOptimizeSuggestionSupport",
    "PartitionRebuildSuggestionSupport",
    "PartitionRepairSuggestionSupport",
    "PartitionRetentionSuggestionSupport",
    "PartitionTableDropSuggestionSupport",
    "PartitionSubAddSuggestionSupport",
    "PartitionSubDropSuggestionSupport",
    "PartitionSubSplitSuggestionSupport",
    "PartitionSubMergeSuggestionSupport",
    "PartitionSubMoveSuggestionSupport",
    "PartitionSubExchangeSuggestionSupport",
    "PartitionSubCoalesceSuggestionSupport",
    "CreateTableSuggestionSupport",
    "DropTableSuggestionSupport",
    "AlterTableSuggestionSupport",
    "AlterAddColumnSuggestionSupport",
    "AlterDropColumnSuggestionSupport",
    "AlterRenameColumnSuggestionSupport",
    "AlterModifyColumnSuggestionSupport",
    "AlterReorderColumnSuggestionSupport",
    "AlterAddIndexSuggestionSupport",
    "AlterDropIndexSuggestionSupport",
    "AlterRenameIndexSuggestionSupport",
    "AlterAddConstraintSuggestionSupport",
    "AlterDropConstraintSuggestionSupport",
    "AlterRenameConstraintSuggestionSupport",
    "AlterAddPrimaryKeySuggestionSupport",
    "AlterDropPrimaryKeySuggestionSupport",
    "AlterCommentSuggestionSupport",
    "AlterCreateSequenceSuggestionSupport",
    "AlterDropSequenceSuggestionSupport",
    "AlterAlterSequenceSuggestionSupport",
    "AlterPartitionSuggestionSupport",
    "AlterTableOptionsSuggestionSupport",
    "AlterRenameTableSuggestionSupport",
    "DataCopySuggestionSupport",
    "TableReshapeSuggestionSupport",
    "TableSwapSuggestionSupport",
    "PartitionSchemeChangeSuggestionSupport",
    "ColumnTypeSuggestionSupport",
    "DataAdapterSuggestionSupport",
    "DataTypeSuggestionSupport",
    "IndexTypeSuggestionSupport",
    "GeneratedKeySuggestionSupport",
    "DMLReturningSuggestionSupport",
    "StringConcatenationSuggestionSupport",
    "CreateTableLayoutSuggestionSupport",
    "FunctionSuggestionSupport",
    "TextEncodingSuggestionSupport",
    "StorageEngineSuggestionSupport",
    "ExplainFormatSuggestionSupport",
]
