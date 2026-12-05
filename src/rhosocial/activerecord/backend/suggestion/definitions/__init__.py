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
from ...partition_state import PartitionSuggestionState
from .table_options import (
    ExplainFormatSuggestion,
    StorageEngineSuggestion,
    TextEncodingSuggestion,
)
from .partition import (
    PartitionFallback,
    PartitionKeyForm,
    PartitionMode,
    PartitionProperty,
    PartitionRequest,
    PartitionPropertyReport,
    PartitionStrategy,
    PartitionSubpartition,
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
    ConstraintKind,
    PruningVerdict,
    PartitionPruningFallback,
    PartitionPruningRequest,
    PartitionPruningSuggestion,
)
from .property import SuggestionPropertyReport, suggestion_property_reports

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
    "PartitionAddSuggestion",
    "PartitionPropertyReport",
    "SuggestionPropertyReport",
    "suggestion_property_reports",
    "PartitionRequest",
    "PartitionStrategy",
    "PartitionKeyForm",
    "PartitionMode",
    "PartitionProperty",
    "PartitionFallback",
    "PartitionSuggestionState",
    "PartitionSubpartition",
    "partition_property_reports",
    "PartitionSuggestionOutcome",
    "PartitionBuildSuggestion",
    "PartitionDropSuggestion",
    "PartitionMergeSuggestion",
    "PartitionRetentionSuggestion",
    "PartitionSplitSuggestion",
    "PartitionTableAlterSuggestion",
    "PartitionTableDropSuggestion",
    "ConstraintKind",
    "PruningVerdict",
    "PartitionPruningFallback",
    "PartitionPruningRequest",
    "PartitionPruningSuggestion",
]
