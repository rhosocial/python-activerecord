# tests/rhosocial/activerecord_test/feature/migration/test_table_migration.py
"""Create, alter and drop are the three points of one table's migration.

A demo ActiveRecord class drives the whole lifecycle against offline dialects
only -- SQLite is the no-server backend available in core tests. No partition
logic runs on this path: a CREATE carries the model's declaration untouched and
an ALTER exposes the scheme-change point without resolving it.
"""

from dataclasses import replace
from typing import Optional

import pytest

from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.statements import (
    AddColumnAction,
    AlterColumnAction,
    AlterTableStatement,
    CreateTableStatement,
    DropColumnAction,
    DropIndexStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    IndexDefinition,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.migration import (
    MigrationContext,
    TableMigration,
    TableMigrationOperation,
    resolve_suggestions,
)
from rhosocial.activerecord.model import ActiveRecord


class DemoAccount(ActiveRecord):
    """The demo model: one concrete class is enough for CREATE and DROP."""

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    __table_indexes__ = [IndexDefinition(None, name="idx_demo_name", columns=["name"])]

    id: Optional[int] = None
    name: str = ""
    balance: float = 0.0


class DemoAccountV2(ActiveRecord):
    """The next state of the same table: add, drop and retype columns."""

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: int = 0
    email: Optional[str] = None


class DemoAccountWithEmail(ActiveRecord):
    """A state SQLite can reach in place: one added column, nothing else."""

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: str = ""
    balance: float = 0.0
    email: Optional[str] = None


def _sqlite_backend() -> SQLiteBackend:
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    return backend


def _tables(backend: SQLiteBackend) -> set:
    rows = (
        backend.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'",
            options=ExecutionOptions(
                stmt_type=StatementType.SELECT, process_result_set=True
            ),
        ).data
        or []
    )
    return {row["name"] for row in rows if not row["name"].startswith("sqlite_")}


def _columns(backend: SQLiteBackend, table: str) -> set:
    rows = (
        backend.execute(
            f"PRAGMA table_info({table})",
            options=ExecutionOptions(
                stmt_type=StatementType.SELECT, process_result_set=True
            ),
        ).data
        or []
    )
    return {row["name"] for row in rows}


# -- CREATE: the start point ------------------------------------------------


def test_create_needs_only_the_model_class():
    migration = TableMigration.create(DemoAccount, SQLiteDialect())

    assert migration.operation is TableMigrationOperation.CREATE
    assert migration.table_name == "demo_accounts"
    assert migration.plan is None
    assert migration.suggestion_points == ()
    assert migration.is_empty is False

    create = migration.statements[0]
    assert isinstance(create, CreateTableStatement)
    # SQLite's own layout answer splits indexes out of CREATE TABLE.
    assert len(migration.statements) == 2
    sql = create.to_sql()[0]
    assert 'CREATE TABLE "demo_accounts"' in sql
    assert '"idx_demo_name"' in migration.statements[1].to_sql()[0]


def test_create_carries_no_partition_on_the_default_path():
    migration = TableMigration.create(DemoAccount, SQLiteDialect())
    assert migration.statements[0].partition is None


def test_create_prefers_inline_when_the_caller_says_so():
    migration = TableMigration.create(
        DemoAccountWithEmail, SQLiteDialect(), prefer_inline=True
    )
    assert len(migration.statements) == 1
    assert migration.statements[0].to_sql()[0].startswith('CREATE TABLE "demo_accounts"')


# -- ALTER: the state transformation ----------------------------------------


def test_alter_computes_the_difference_between_old_and_new():
    migration = TableMigration.alter(DemoAccount, DemoAccountV2, SQLiteDialect())

    assert migration.operation is TableMigrationOperation.ALTER
    assert migration.table_name == "demo_accounts"
    assert migration.plan is not None
    assert migration.statements == tuple(migration.plan.statements)

    actions = [
        statement.action
        for statement in migration.statements
        if isinstance(statement, AlterTableStatement)
    ]
    kinds = {type(action) for action in actions}
    assert AddColumnAction in kinds
    assert DropColumnAction in kinds
    assert AlterColumnAction in kinds

    added = next(a for a in actions if isinstance(a, AddColumnAction))
    assert added.column.name == "email"
    dropped = next(a for a in actions if isinstance(a, DropColumnAction))
    assert dropped.column_name == "balance"


def test_alter_exposes_multi_step_points_instead_of_guessing():
    migration = TableMigration.alter(DemoAccount, DemoAccountV2, SQLiteDialect())
    # The demo drops an index, which is a strategy decision, not a single ALTER:
    # it stays a frozen point for a backend suggestion to resolve.
    assert [type(point).__name__ for point in migration.suggestion_points] == [
        "TableIndexChangeSuggestion"
    ]


def test_alter_rejects_two_different_tables():
    class OtherTable(ActiveRecord):
        @classmethod
        def table_name(cls) -> str:
            return "other_accounts"

        id: Optional[int] = None

    with pytest.raises(ValueError, match="one table"):
        TableMigration.alter(DemoAccount, OtherTable, SQLiteDialect())


class _IndexDroppingDialect(DummyDialect):
    """A backend suggestion that turns the index point into a concrete statement."""

    def suggest_table_index_change(self, point):
        return replace(
            point,
            operations=(
                DropIndexStatement(
                    self,
                    index=Index(self, "idx_demo_name"),
                    table=Table(self, point.table_name),
                ),
            ),
        )


def test_resolving_points_extends_the_executable_chain():
    dialect = _IndexDroppingDialect()
    migration = TableMigration.alter(DemoAccount, DemoAccountV2, dialect)
    planned = migration.executable_statements()

    resolution = resolve_suggestions(migration.plan, dialect)

    assert [entry.state for entry in resolution.entries] == ["actions"]
    resolved = migration.executable_statements()
    assert len(resolved) == len(planned) + 1
    assert isinstance(resolved[-1], DropIndexStatement)


# -- DROP: the end point -----------------------------------------------------


def test_drop_needs_only_the_model_class():
    migration = TableMigration.drop(DemoAccount, SQLiteDialect())

    assert migration.operation is TableMigrationOperation.DROP
    assert migration.table_name == "demo_accounts"
    assert len(migration.statements) == 1
    assert isinstance(migration.statements[0], DropTableStatement)
    assert migration.statements[0].to_sql()[0] == 'DROP TABLE "demo_accounts"'


def test_drop_keeps_the_callers_dependency_flags():
    migration = TableMigration.drop(
        DemoAccount, SQLiteDialect(), if_exists=True
    )
    assert migration.statements[0].if_exists is True


# -- The lifecycle, executed offline on SQLite -------------------------------


def test_lifecycle_round_trip_on_offline_sqlite():
    backend = _sqlite_backend()
    try:
        ctx = MigrationContext(backend)

        ctx.apply(TableMigration.create(DemoAccount, backend.dialect).statements)
        assert "demo_accounts" in _tables(backend)
        assert "email" not in _columns(backend, "demo_accounts")

        ctx.apply(
            TableMigration.alter(
                DemoAccount, DemoAccountWithEmail, backend.dialect
            ).statements
        )
        assert "email" in _columns(backend, "demo_accounts")

        ctx.apply(TableMigration.drop(DemoAccountWithEmail, backend.dialect).statements)
        assert "demo_accounts" not in _tables(backend)
    finally:
        backend.disconnect()
