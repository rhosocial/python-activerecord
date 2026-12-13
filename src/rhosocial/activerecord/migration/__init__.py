# src/rhosocial/activerecord/migration/__init__.py
"""ActiveRecord-layer schema planning: the Migrator and its table manager.

Only the model-level DDL planning lives here: build statements from a
declaration, plan create / alter / drop, and execute the plan with the
backend's own failure policy.  Versioned migration steps, their records and
the table-reshape executor are not part of this package.
"""

from .manager import (
    AlterTableRefusedError,
    AsyncTableMigrationManager,
    MigrationManagerDisabledError,
    TableMigrationManager,
)
from .outcome import SchemaChangeOutcome
from .schema_change import diff_declarations, plan_changes, resolve_suggestions

__all__ = [
    "AlterTableRefusedError",
    "AsyncTableMigrationManager",
    "MigrationManagerDisabledError",
    "SchemaChangeOutcome",
    "diff_declarations",
    "plan_changes",
    "resolve_suggestions",
    "TableMigrationManager",
]
