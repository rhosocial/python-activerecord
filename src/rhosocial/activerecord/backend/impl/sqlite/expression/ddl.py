# src/rhosocial/activerecord/backend/impl/sqlite/expression/ddl.py
"""SQLite migration-facing DDL surface.

Re-exports the base DDL statements/actions that SQLite supports, plus the
SQLite-specific DDL/maintenance statements. Import migration DDL from this
module (or from ``...impl.sqlite.expression``) so migrations stay bound to the
SQLite backend's own expression namespace.

SQLite ALTER TABLE is intentionally limited (no in-place column type/constraint
rewrite). The supported alter actions are listed in ``SQLITE_SUPPORTED_ALTER_ACTIONS``.
"""

from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AlterTableStatement,
    AlterTableAction,
    AlterTableActionType,
    AddColumnAction,
    DropColumnAction,
    RenameColumnAction,
    RenameTableAction,
)
from rhosocial.activerecord.backend.expression.statements.ddl_index import (
    CreateIndexStatement,
    DropIndexStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_view import (
    CreateViewStatement,
    DropViewStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_trigger import (
    CreateTriggerStatement,
    DropTriggerStatement,
)

from .statements.attach import SQLiteAttachStatement, SQLiteDetachStatement
from .statements.reindex import SQLiteReindexStatement
from .statements.vacuum import SQLiteVacuumStatement, SQLiteAnalyzeStatement
from .statements.virtual_table import (
    SQLiteCreateVirtualTableStatement,
    SQLiteDropVirtualTableStatement,
)
from .statements.fts5 import SQLiteFTS5CreateVirtualTable
from .statements.rtree import SQLiteRTreeCreateVirtualTable
from .statements.geopoly import SQLiteGeopolyCreateVirtualTable

# SQLite supports only a subset of ALTER TABLE actions. Migrations must not emit
# unsupported actions (e.g. alter column type/default/constraint in place); use a
# table-rebuild migration instead.
SQLITE_SUPPORTED_ALTER_ACTIONS = (
    AlterTableActionType.ADD_COLUMN,
    AlterTableActionType.DROP_COLUMN,
    AlterTableActionType.RENAME_COLUMN,
    AlterTableActionType.RENAME_TABLE,
)

__all__ = [
    "CreateTableStatement",
    "DropTableStatement",
    "AlterTableStatement",
    "AlterTableAction",
    "AlterTableActionType",
    "AddColumnAction",
    "DropColumnAction",
    "RenameColumnAction",
    "RenameTableAction",
    "CreateIndexStatement",
    "DropIndexStatement",
    "CreateViewStatement",
    "DropViewStatement",
    "CreateTriggerStatement",
    "DropTriggerStatement",
    "SQLiteAttachStatement",
    "SQLiteDetachStatement",
    "SQLiteReindexStatement",
    "SQLiteVacuumStatement",
    "SQLiteAnalyzeStatement",
    "SQLiteCreateVirtualTableStatement",
    "SQLiteDropVirtualTableStatement",
    "SQLiteFTS5CreateVirtualTable",
    "SQLiteRTreeCreateVirtualTable",
    "SQLiteGeopolyCreateVirtualTable",
    "SQLITE_SUPPORTED_ALTER_ACTIONS",
]
