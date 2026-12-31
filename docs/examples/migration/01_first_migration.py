# docs/examples/migration/01_first_migration.py
"""Your first migration: dry-run -> UP -> DOWN, with version records.

Runs entirely against a temporary SQLite database (no server needed).
Demonstrates the function-style migration API:
  - a module-level @migration function using ctx.apply(...)
  - a table composed with backend expressions: CreateTableStatement / ColumnDefinition
  - the integer key supplied by the dialect's generated-key suggestion (column_parts)
  - run_migration_group with dry_run=True (renders SQL, writes nothing)
  - a real UP with a JSONFileMigrationRecordStore
  - a DOWN that rolls back and clears the applied version

The model is the declaration surface: it states the fields and their storage
types. The migration owns the statements -- the model never renders SQL.
"""

import os
import tempfile
from typing import Annotated, Optional

from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.migration import (
    migration,
    MigrationDirection,
    run_migration_group,
)
from rhosocial.activerecord.backend.migration.record import JSONFileMigrationRecordStore
from rhosocial.activerecord.backend.suggestion import column_parts
from rhosocial.activerecord.base import (
    IdentityAttribute,
    UseColumnAttributes,
    UseSqlType,
)
from rhosocial.activerecord.model import ActiveRecord


class User(ActiveRecord):
    """The declaration surface: an explicit identity key and one name column."""

    @classmethod
    def table_name(cls) -> str:
        return "users"

    id: Annotated[
        Optional[int],
        UseSqlType(IntegerType()),
        UseColumnAttributes(IdentityAttribute()),
    ] = None
    name: Annotated[str, UseSqlType(VarCharType(length=64))]


@migration("v001_create_users", description="create the initial users table")
def create_users(ctx):
    dialect = ctx.backend.dialect
    if ctx.direction == MigrationDirection.UP:
        # The dialect answers the key question; the column definition carries the answer.
        id_type, id_attributes = column_parts(dialect, IntegerType(dialect))
        ctx.apply(
            CreateTableStatement(
                dialect,
                Table(dialect, User.table_name()),
                [
                    ColumnDefinition(
                        dialect,
                        "id",
                        id_type,
                        constraints=[
                            ColumnConstraint(
                                dialect, branch=ColumnPrimaryKeyConstraint(dialect)
                            )
                        ],
                        attributes=id_attributes,
                    ),
                    ColumnDefinition(
                        dialect,
                        "name",
                        VarCharType(dialect, 64),
                        constraints=[
                            ColumnConstraint(
                                dialect, branch=ColumnNotNullConstraint(dialect)
                            )
                        ],
                    ),
                ],
            )
        )
    else:
        ctx.apply(
            DropTableStatement(dialect, Table(dialect, User.table_name()), if_exists=True)
        )


def main():
    db_path = tempfile.mktemp(suffix=".db")
    rec_path = tempfile.mktemp(suffix=".json")
    backend = SQLiteBackend(connection_config=SQLiteConnectionConfig(database=db_path))
    backend.connect()
    try:
        store = JSONFileMigrationRecordStore(rec_path)
        fqn = f"{__name__}:create_users"

        # 1) dry run — nothing is written
        preview = run_migration_group(backend, [fqn], dry_run=True)
        print("== dry run ==")
        print("  statements:", preview.dry_run_total)
        for label, sql, _params in preview.dry_run_sql:
            print(f"  [{label}] {sql}")
        print("  records written:", preview.records_written)

        # 2) real UP — applies the DDL and writes a version record
        up = run_migration_group(backend, [fqn], record_store=store)
        print("\n== UP ==")
        print("  applied:", up.applied)
        print("  versions:", up.versions)
        print("  records written:", up.records_written)
        print("  applied versions:", [r.version for r in store.get_applied()])

        # 3) DOWN — rolls back and removes the applied version
        down = run_migration_group(
            backend, [fqn], direction=MigrationDirection.DOWN, record_store=store
        )
        print("\n== DOWN ==")
        print("  rolled back:", down.rolled_back)
        print("  applied versions after rollback:", [r.version for r in store.get_applied()])
    finally:
        backend.disconnect()
        for path in (db_path, rec_path):
            if os.path.exists(path):
                os.remove(path)


if __name__ == "__main__":
    main()
