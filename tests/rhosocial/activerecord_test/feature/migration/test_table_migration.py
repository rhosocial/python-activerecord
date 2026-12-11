# tests/rhosocial/activerecord_test/feature/migration/test_table_migration.py
"""Create, alter and drop are the three points of one table's migration.

A demo ActiveRecord class drives the whole lifecycle against offline dialects
only -- SQLite is the no-server backend available in core tests.  The manager is
bound to the target model; ``alter_table`` takes the source declaration as its
argument.
"""

from dataclasses import replace
from typing import Optional

import pytest

from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.statements import (
    AddColumnAction,
    AlterColumnAction,
    AlterTableStatement,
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
from rhosocial.activerecord.base.ddl_execution import TableDDLOperation
from rhosocial.activerecord.migration import (
    AlterTableRefusedError,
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


class DemoAccountPlain(ActiveRecord):
    """The same table without an index: an ALTER pair with no strategy point."""

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: str = ""
    balance: float = 0.0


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
            options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
        ).data
        or []
    )
    return {row["name"] for row in rows if not row["name"].startswith("sqlite_")}


def _columns(backend: SQLiteBackend, table: str) -> set:
    rows = (
        backend.execute(
            f"PRAGMA table_info({table})",
            options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
        ).data
        or []
    )
    return {row["name"] for row in rows}


# -- CREATE: the start point ------------------------------------------------


def test_create_plan_needs_only_the_model_class():
    manager = DemoAccount.migrator(dialect=SQLiteDialect())
    plan = manager.create_table_plan()

    assert plan.operation is TableDDLOperation.CREATE
    assert plan.table_name == "demo_accounts"
    assert plan.statements
    # SQLite's own layout answer splits indexes out of CREATE TABLE.
    assert len(plan.statements) == 2
    sql = plan.statements[0].to_sql()[0]
    assert 'CREATE TABLE "demo_accounts"' in sql
    assert '"idx_demo_name"' in plan.statements[1].to_sql()[0]


def test_create_plan_carries_no_partition_on_the_default_path():
    manager = DemoAccount.migrator(dialect=SQLiteDialect())
    assert manager.create_table_plan().statements[0].partition is None


def test_create_prefers_inline_when_the_caller_says_so():
    manager = DemoAccountWithEmail.migrator(dialect=SQLiteDialect())
    plan = manager.create_table_plan(prefer_inline=True)
    assert len(plan.statements) == 1
    assert plan.statements[0].to_sql()[0].startswith('CREATE TABLE "demo_accounts"')


# -- ALTER: the state transformation ----------------------------------------


def test_alter_plan_computes_the_difference_from_the_source_model():
    manager = DemoAccountV2.migrator(dialect=SQLiteDialect())
    plan = manager.alter_table_plan(DemoAccount)

    assert [type(statement).__name__ for statement in plan.statements]
    actions = [
        statement.action
        for statement in plan.statements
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


def test_alter_plan_exposes_multi_step_points_instead_of_guessing():
    manager = DemoAccountV2.migrator(dialect=SQLiteDialect())
    plan = manager.alter_table_plan(DemoAccount)
    # The demo drops an index, which is a strategy decision, not a single ALTER:
    # it stays a frozen point for a backend suggestion to resolve.
    assert [type(point).__name__ for point in plan.suggestion_points] == [
        "TableIndexChangeSuggestion"
    ]


def test_alter_plan_rejects_two_different_tables():
    class OtherTable(ActiveRecord):
        @classmethod
        def table_name(cls) -> str:
            return "other_accounts"

        id: Optional[int] = None

    manager = DemoAccountV2.migrator(dialect=SQLiteDialect())
    with pytest.raises(ValueError, match="one table"):
        manager.alter_table_plan(OtherTable)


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


def test_alter_execution_refuses_unresolved_points():
    manager = DemoAccountV2.migrator(dialect=DummyDialect())
    with pytest.raises(AlterTableRefusedError) as caught:
        manager.alter_table_ddl_plan(DemoAccount)
    assert caught.value.entries


def test_resolving_points_extends_the_executable_chain():
    dialect = _IndexDroppingDialect()
    manager = DemoAccountV2.migrator(dialect=dialect)
    plan = manager.alter_table_plan(DemoAccount)
    planned = len(plan.statements)

    resolve_suggestions(plan, dialect)

    assert len(plan.statements) == planned + 1
    assert isinstance(plan.statements[-1], DropIndexStatement)


def test_alter_ddl_plan_is_complete_when_the_dialect_answers():
    dialect = _IndexDroppingDialect()
    manager = DemoAccountV2.migrator(dialect=dialect)
    plan = manager.alter_table_ddl_plan(DemoAccount)

    assert plan.operation is TableDDLOperation.ALTER
    assert plan.table_name == "demo_accounts"
    assert any(isinstance(statement, DropIndexStatement) for statement in plan.statements)


# -- DROP: the end point -----------------------------------------------------


def test_drop_plan_needs_only_the_model_class():
    manager = DemoAccount.migrator(dialect=SQLiteDialect())
    plan = manager.drop_table_plan()

    assert plan.operation is TableDDLOperation.DROP
    assert plan.table_name == "demo_accounts"
    assert len(plan.statements) == 1
    assert isinstance(plan.statements[0], DropTableStatement)
    assert plan.statements[0].to_sql()[0] == 'DROP TABLE "demo_accounts"'


def test_drop_plan_keeps_the_callers_dependency_flags():
    manager = DemoAccount.migrator(dialect=SQLiteDialect())
    plan = manager.drop_table_plan(if_exists=True)
    assert plan.statements[0].if_exists is True


# -- The lifecycle, executed offline on SQLite -------------------------------


def test_lifecycle_round_trip_on_offline_sqlite():
    backend = _sqlite_backend()
    try:
        DemoAccountPlain.migrator(backend=backend).create_table()
        assert "demo_accounts" in _tables(backend)
        assert "email" not in _columns(backend, "demo_accounts")

        DemoAccountWithEmail.migrator(backend=backend).alter_table(DemoAccountPlain)
        assert "email" in _columns(backend, "demo_accounts")

        DemoAccountWithEmail.migrator(backend=backend).drop_table()
        assert "demo_accounts" not in _tables(backend)
    finally:
        backend.disconnect()
