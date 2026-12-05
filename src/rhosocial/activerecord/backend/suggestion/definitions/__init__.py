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
    IndexStatementSuggestion,
    IndexTypeSuggestion,
    IntrospectionScopeSuggestion,
    JSONAccessOperatorSuggestion,
    CreateTableLayoutSuggestion,
    UpsertSyntaxSuggestion,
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
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpReadPlan,
    FollowUpTiming,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    ReturningConsistency,
    FollowUpLock,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
    follow_up_read,
)
from .table_options import (
    ExplainFormatSuggestion,
    StorageEngineSuggestion,
    TextEncodingSuggestion,
)
from .partition import (
    PartitionRequest,
    PartitionPropertyReport,
    partition_property_reports,
    PartitionSuggestionOutcome,
    PartitionAddSuggestion,
    PartitionBuildSuggestion,
    PartitionDropSuggestion,
    PartitionMergeSuggestion,
    PartitionRetentionSuggestion,
    PartitionSplitSuggestion,
    PartitionTableAlterSuggestion,
    PartitionTableDropSuggestion,
)
from .property import SuggestionPropertyReport, suggestion_property_reports

__all__ = [
    "ColumnReorderSuggestion",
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
    "IndexStatementSuggestion",
    "IndexTypeSuggestion",
    "IntrospectionScopeSuggestion",
    "JSONAccessOperatorSuggestion",
    "CreateTableLayoutSuggestion",
    "UpsertSyntaxSuggestion",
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
    "FollowUpKeySource",
    "FollowUpReadPlan",
    "FollowUpTiming",
    "ObjectKind",
    "PrimaryKeyShape",
    "ReturningColumns",
    "ReturningConsistency",
    "FollowUpLock",
    "ReturningMechanism",
    "ReturningResult",
    "ReturningScope",
    "BatchKeyLayout",
    "ReturningValueType",
    "follow_up_read",
    "TextEncodingSuggestion",
    "StorageEngineSuggestion",
    "ExplainFormatSuggestion",
    "PartitionAddSuggestion",
    "PartitionPropertyReport",
    "SuggestionPropertyReport",
    "suggestion_property_reports",
    "PartitionRequest",
    "partition_property_reports",
    "PartitionSuggestionOutcome",
    "PartitionBuildSuggestion",
    "PartitionDropSuggestion",
    "PartitionMergeSuggestion",
    "PartitionRetentionSuggestion",
    "PartitionSplitSuggestion",
    "PartitionTableAlterSuggestion",
    "PartitionTableDropSuggestion",
]
