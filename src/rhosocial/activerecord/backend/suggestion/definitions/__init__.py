# src/rhosocial/activerecord/backend/suggestion/definitions/__init__.py
"""Value definitions for suggestion returns.

One dataclass per ``suggest_*`` protocol method. These describe the *shape* of
a backend's answer; concrete backends construct and return them. The fields are
the serialized contract. A value may also carry derived accessors that are pure
functions of those fields (``is_immediate``, ``rows_per_batch``), so the
derivation is defined once beside the data. Renderers, dialect/version checks
and caller policy are deliberately absent -- a suggestion is a complete
decision, not SQL and not a strategy.
"""

from .batch_limits import BatchLimitsSuggestion
from .isolation_levels import IsolationLevelsSuggestion
from .change_plan import (
    ChangePointFallback,
    ColumnReorderSuggestion,
    PartitionSchemeChangeSuggestion,
    SuggestionPoint,
    TableConstraintChangeSuggestion,
    TableIndexChangeSuggestion,
)
from .column_types import ColumnTypeSuggestion, SpecificColumnTypeSuggestion
from .functions import FunctionSuggestion
from .data_adapters import DataAdapterSuggestion, SpecificDataAdapterSuggestion
from .data_types import (
    DataTypeSuggestion,
    SpecificDataTypeSuggestion,
    SubstituteTypeSuggestion,
)
from .general import (
    ConcatenationFunctionSuggestion,
    IndexTypeSuggestion,
    CreateTableLayoutSuggestion,
)
from .generated_key import (
    GeneratedKeyAction,
    GeneratedKeyOptionReport,
    GeneratedKeyOptions,
    GeneratedKeyOrigin,
    GeneratedKeyPreference,
    GeneratedKeyRequest,
    GeneratedKeySequencePlan,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    accepted_option_values,
    option_reports,
)
from .dml_returning import (
    BatchKeyLayout,
    DMLOperation,
    DMLReturningFallback,
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpReadPlan,
    FollowUpTiming,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    FollowUpLock,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    follow_up_read,
)
from .state import SuggestionAnswerStatus, SuggestionValueState

from .table_options import (
    ExplainFormatSuggestion,
    StorageEngineSuggestion,
    TextEncodingSuggestion,
)
from .table_reshape import (
    DataCopyRequest,
    DataCopyRoute,
    DataCopySuggestion,
    DependentsPolicy,
    DependentObject,
    IdentityPolicy,
    NativeRebuildPlan,
    ReshapeMode,
    ReshapeProperty,
    ReshapeRoute,
    ReshapeStep,
    ReshapeStepRole,
    ReshapeStrategy,
    SwapStrategy,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapRequest,
    TableSwapSuggestion,
)
from .partition_build_suggestion import PartitionBuildSuggestion
from .partition_add_suggestion import PartitionAddSuggestion
from .partition_drop_suggestion import PartitionDropSuggestion
from .partition_truncate_suggestion import PartitionTruncateSuggestion
from .partition_detach_suggestion import PartitionDetachSuggestion
from .partition_attach_suggestion import PartitionAttachSuggestion
from .partition_exchange_suggestion import PartitionExchangeSuggestion
from .partition_split_suggestion import PartitionSplitSuggestion
from .partition_merge_suggestion import PartitionMergeSuggestion
from .partition_coalesce_suggestion import PartitionCoalesceSuggestion
from .partition_remove_partitioning_suggestion import PartitionRemovePartitioningSuggestion
from .partition_move_suggestion import PartitionMoveSuggestion
from .partition_analyze_suggestion import PartitionAnalyzeSuggestion
from .partition_check_suggestion import PartitionCheckSuggestion
from .partition_optimize_suggestion import PartitionOptimizeSuggestion
from .partition_rebuild_suggestion import PartitionRebuildSuggestion
from .partition_repair_suggestion import PartitionRepairSuggestion
from .partition_retention_suggestion import PartitionRetentionSuggestion
from .partition_table_drop_suggestion import PartitionTableDropSuggestion
from .partition_sub_add_suggestion import PartitionSubAddSuggestion
from .partition_sub_drop_suggestion import PartitionSubDropSuggestion
from .partition_sub_split_suggestion import PartitionSubSplitSuggestion
from .partition_sub_merge_suggestion import PartitionSubMergeSuggestion
from .partition_sub_move_suggestion import PartitionSubMoveSuggestion
from .partition_sub_exchange_suggestion import PartitionSubExchangeSuggestion
from .partition_sub_coalesce_suggestion import PartitionSubCoalesceSuggestion
from .create_table_suggestion import CreateTableSuggestion
from .drop_table_suggestion import DropTableSuggestion
from .alter_table import (
    AlterStep,
    AlterStepRole,
    AlterTableProperty,
    AlterTableRequest,
    AlterTableSuggestion,
    ColumnChangeShape,
    ColumnPosition,
    ColumnPositionKind,
    CommentChangeShape,
    CommentTarget,
    ConstraintChangeShape,
    DataMovePlan,
    DataMoveRole,
    DataMoveStep,
    IndexChangeShape,
    SequenceChangeShape,
    TableOptionsChangeShape,
    TableRebuildPlan,
)
from .table_lifecycle import (
    ColumnShape,
    CommentShape,
    ConstraintKind,
    ConstraintShape,
    CreateTableProperty,
    CreateTableRequest,
    DropTableProperty,
    DropTableRequest,
    IndexShape,
    TableKind,
    TableObjectKind,
    TableObjectOperation,
    has_plan_facts,
    supplied_properties,
)
from .table_plan import (
    CreateTableFallback,
    DropTableFallback,
    FailurePolicy,
    SequenceDisposition,
    TableAdvisory,
    TableStep,
    TableStepRole,
    add_constraint_statements,
    chain_advisories,
    comment_statements,
    constraint_step_statements,
    create_index_statements,
    create_table_steps,
    dependent_constraint_statement,
    dependent_constraint_statements,
    dialect_transactional_ddl,
    drop_table_steps,
    failure_policy,
    generated_key_object,
    sequence_dispositions,
)
from .partition import (
    PartitionKeyForm,
    PartitionMoveTarget,
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    PartitionPropertyReport,
    PartitionStrategy,
    PartitionSubpartition,
    PartitionSuggestionResolution,
    partition_property_reports,
)
from .property import SuggestionPropertyReport, suggestion_property_reports

#: Historical alias: the value-state vocabulary is declared once in ``.state``.
PartitionSuggestionState = SuggestionValueState

__all__ = [
    "ColumnReorderSuggestion",
    "ChangePointFallback",
    "TableConstraintChangeSuggestion",
    "TableIndexChangeSuggestion",
    "PartitionSchemeChangeSuggestion",
    "SuggestionPoint",
    "BatchLimitsSuggestion",
    "IsolationLevelsSuggestion",
    "ColumnTypeSuggestion",
    "SpecificColumnTypeSuggestion",
    "FunctionSuggestion",
    "DataAdapterSuggestion",
    "SpecificDataAdapterSuggestion",
    "DataTypeSuggestion",
    "SpecificDataTypeSuggestion",
    "SubstituteTypeSuggestion",
    "ConcatenationFunctionSuggestion",
    "IndexTypeSuggestion",
    "CreateTableLayoutSuggestion",
    "GeneratedKeyAction",
    "GeneratedKeyOptionReport",
    "GeneratedKeyOptions",
    "GeneratedKeyOrigin",
    "GeneratedKeyPreference",
    "GeneratedKeyRequest",
    "GeneratedKeySequencePlan",
    "GeneratedKeySuggestion",
    "GeneratedMechanism",
    "option_reports",
    "accepted_option_values",
    "DMLReturningRequest",
    "DMLReturningSuggestion",
    "DMLOperation",
    "DMLReturningFallback",
    "FollowUpKeySource",
    "FollowUpReadPlan",
    "FollowUpTiming",
    "ObjectKind",
    "PrimaryKeyShape",
    "ReturningColumns",
    "FollowUpLock",
    "ReturningMechanism",
    "ReturningResult",
    "ReturningScope",
    "BatchKeyLayout",
    "follow_up_read",
    "TextEncodingSuggestion",
    "StorageEngineSuggestion",
    "ExplainFormatSuggestion",
    "SuggestionValueState",
    "SuggestionAnswerStatus",
    "PartitionPropertyReport",
    "SuggestionPropertyReport",
    "suggestion_property_reports",
    "PartitionRequest",
    "PartitionStrategy",
    "PartitionKeyForm",
    "PartitionOperation",
    "PartitionMoveTarget",
    "PartitionProperty",
    "PartitionSuggestionState",
    "PartitionBuildSuggestion",
    "PartitionAddSuggestion",
    "PartitionDropSuggestion",
    "PartitionTruncateSuggestion",
    "PartitionDetachSuggestion",
    "PartitionAttachSuggestion",
    "PartitionExchangeSuggestion",
    "PartitionSplitSuggestion",
    "PartitionMergeSuggestion",
    "PartitionCoalesceSuggestion",
    "PartitionRemovePartitioningSuggestion",
    "PartitionMoveSuggestion",
    "PartitionAnalyzeSuggestion",
    "PartitionCheckSuggestion",
    "PartitionOptimizeSuggestion",
    "PartitionRebuildSuggestion",
    "PartitionRepairSuggestion",
    "PartitionRetentionSuggestion",
    "PartitionTableDropSuggestion",
    "PartitionBuildSuggestion",
    "PartitionAddSuggestion",
    "PartitionDropSuggestion",
    "PartitionTruncateSuggestion",
    "PartitionDetachSuggestion",
    "PartitionAttachSuggestion",
    "PartitionExchangeSuggestion",
    "PartitionSplitSuggestion",
    "PartitionMergeSuggestion",
    "PartitionCoalesceSuggestion",
    "PartitionRemovePartitioningSuggestion",
    "PartitionMoveSuggestion",
    "PartitionAnalyzeSuggestion",
    "PartitionCheckSuggestion",
    "PartitionOptimizeSuggestion",
    "PartitionRebuildSuggestion",
    "PartitionRepairSuggestion",
    "PartitionRetentionSuggestion",
    "PartitionTableDropSuggestion",
    "PartitionSubAddSuggestion",
    "PartitionSubDropSuggestion",
    "PartitionSubSplitSuggestion",
    "PartitionSubMergeSuggestion",
    "PartitionSubMoveSuggestion",
    "PartitionSubExchangeSuggestion",
    "PartitionSubCoalesceSuggestion",
    "CreateTableSuggestion",
    "DropTableSuggestion",
    "AlterTableRequest",
    "AlterTableSuggestion",
    "AlterTableProperty",
    "AlterStep",
    "AlterStepRole",
    "ColumnChangeShape",
    "ColumnPosition",
    "ColumnPositionKind",
    "IndexChangeShape",
    "ConstraintChangeShape",
    "CommentChangeShape",
    "CommentTarget",
    "SequenceChangeShape",
    "TableOptionsChangeShape",
    "DataMoveRole",
    "DataMoveStep",
    "DataMovePlan",
    "TableRebuildPlan",
    "CreateTableRequest",
    "DropTableRequest",
    "TableKind",
    "ConstraintKind",
    "TableObjectKind",
    "TableObjectOperation",
    "CreateTableProperty",
    "DropTableProperty",
    "ColumnShape",
    "IndexShape",
    "ConstraintShape",
    "CommentShape",
    "has_plan_facts",
    "supplied_properties",
    "TableStepRole",
    "FailurePolicy",
    "TableAdvisory",
    "CreateTableFallback",
    "DropTableFallback",
    "SequenceDisposition",
    "TableStep",
    "create_table_steps",
    "drop_table_steps",
    "dependent_constraint_statement",
    "dependent_constraint_statements",
    "sequence_dispositions",
    "create_index_statements",
    "comment_statements",
    "add_constraint_statements",
    "constraint_step_statements",
    "generated_key_object",
    "dialect_transactional_ddl",
    "failure_policy",
    "chain_advisories",
    "PartitionSubpartition",
    "partition_property_reports",
    "PartitionSuggestionResolution",
    "DataCopyRequest",
    "DataCopyRoute",
    "DataCopySuggestion",
    "DependentsPolicy",
    "DependentObject",
    "IdentityPolicy",
    "NativeRebuildPlan",
    "ReshapeMode",
    "ReshapeProperty",
    "ReshapeRoute",
    "ReshapeStep",
    "ReshapeStepRole",
    "ReshapeStrategy",
    "SwapStrategy",
    "TableReshapeRequest",
    "TableReshapeSuggestion",
    "TableSwapRequest",
    "TableSwapSuggestion",
]
