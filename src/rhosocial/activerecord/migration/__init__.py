# src/rhosocial/activerecord/migration/__init__.py
"""ActiveRecord-layer migration management.

This is the $\\mathcal{A}$-side migration system: users write ``up(ctx)`` /
``down(ctx)`` logic, and this package orders, executes and previews (dry-run)
those migrations. It is deliberately separate from ``backend.migration`` (the
backend runtime system) -- backends do not participate in management, they only
supply "how-to" suggestions through the suggestion protocols.

Managed pieces (per activerecord-migration.md formalization):
- ``MigrationContext`` -- what a user's up/down logic sees (suggest + apply + dry-run).
- ``Migration`` -- a versioned up/down pair.
- ``MigrationRunner`` -- ordering, dependency checks, execution, dry-run, records.
- ``SchemaChangeOutcome`` / ``PartitionChangeOutcome`` -- frozen results of the
  user-facing ``ctx.plan_schema_change()`` / ``ctx.plan_partition_change()``
  entry points, applied through ``ctx.apply_change()``.
"""

from .context import AsyncMigrationContext, MigrationContext
from .core import AsyncMigration, Migration
from .errors import IrreversibleMigrationError
from .outcome import PartitionChangeOutcome, SchemaChangeOutcome
from .runner import (
    AsyncMigrationRunner,
    MigrationRunner,
    MigrationError,
    MigrationDependencyError,
    MigrationAlreadyAppliedError,
    MigrationConfirmationRequired,
    MigrationNotAppliedError,
)
from .record import (
    AsyncDatabaseMigrationRecordStore,
    AsyncMigrationPhaseStore,
    AsyncMigrationRecordStore,
    DatabaseMigrationRecordStore,
    FileMigrationRecordStore,
    InMemoryMigrationRecordStore,
    MigrationPhaseRecord,
    MigrationPhaseStore,
    MigrationRecord,
    MigrationRecordStore,
    decode_checkpoint,
    encode_checkpoint,
)
from .reshape import (
    AsyncReshapeExecutor,
    InMemoryReshapeCheckpointStore,
    ReshapeCheckpointStore,
    ReshapeExecutionError,
    ReshapeExecutor,
    ReshapePhase,
    ReshapePhaseResult,
    ReshapePhaseStatus,
    ReshapePlan,
    ReshapeResult,
)
from .schema_change import (
    diff_declarations,
    plan_changes,
    ChangePlan,
    FieldChange,
    resolve_point,
    resolve_suggestions,
    ResolvedSuggestion,
    SuggestionResolution,
)
from .manager import (
    AlterTableRefusedError,
    AsyncPartitionOperations,
    AsyncTableMigrationManager,
    MigrationManagerDisabledError,
    PartitionOperations,
    TableMigrationManager,
)

__all__ = [
    "MigrationContext",
    "AsyncMigrationContext",
    "Migration",
    "AsyncMigration",
    "MigrationRunner",
    "AsyncMigrationRunner",
    "MigrationError",
    "MigrationDependencyError",
    "MigrationAlreadyAppliedError",
    "MigrationConfirmationRequired",
    "IrreversibleMigrationError",
    "MigrationNotAppliedError",
    "MigrationRecord",
    "MigrationRecordStore",
    "InMemoryMigrationRecordStore",
    "FileMigrationRecordStore",
    "MigrationPhaseRecord",
    "MigrationPhaseStore",
    "AsyncMigrationRecordStore",
    "AsyncMigrationPhaseStore",
    "DatabaseMigrationRecordStore",
    "AsyncDatabaseMigrationRecordStore",
    "encode_checkpoint",
    "decode_checkpoint",
    "ReshapePlan",
    "ReshapeExecutor",
    "AsyncReshapeExecutor",
    "ReshapePhase",
    "ReshapePhaseStatus",
    "ReshapePhaseResult",
    "ReshapeResult",
    "ReshapeExecutionError",
    "ReshapeCheckpointStore",
    "InMemoryReshapeCheckpointStore",
    "diff_declarations",
    "plan_changes",
    "ChangePlan",
    "FieldChange",
    "resolve_point",
    "resolve_suggestions",
    "ResolvedSuggestion",
    "SuggestionResolution",
    "SchemaChangeOutcome",
    "PartitionChangeOutcome",
    "TableMigrationManager",
    "AsyncTableMigrationManager",
    "PartitionOperations",
    "AsyncPartitionOperations",
    "MigrationManagerDisabledError",
    "AlterTableRefusedError",
]
