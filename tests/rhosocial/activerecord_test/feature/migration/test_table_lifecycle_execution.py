# tests/rhosocial/activerecord_test/feature/migration/test_table_lifecycle_execution.py
"""The model-level CREATE TABLE / DROP TABLE chain, executed.

Creating or dropping a table is an ordered chain, and the backend decides both
its order and what a failure may promise.  These tests drive real SQLite
databases: SQLite answers ``ATOMIC``, so the chain rolls back; a dialect that
declares non-transactional DDL still runs the chain, and the executor stops at
the failure and reports what remains applied.
"""

from dataclasses import replace
from typing import Optional

import pytest

try:  # Python 3.8 has no typing.Annotated
    from typing import Annotated
except ImportError:  # pragma: no cover - only on 3.8
    from typing_extensions import Annotated

from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.statements import CreateIndexStatement
from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.suggestion import (
    FailurePolicy,
    TableAdvisory,
    TableStep,
    TableStepRole,
)
from rhosocial.activerecord.base import UseIndex
from rhosocial.activerecord.base.ddl_execution import (
    AsyncTableDDLExecutor,
    TableDDLExecutionError,
    TableDDLExecutor,
    TableDDLOperation,
)
from rhosocial.activerecord.migration import MigrationContext
from rhosocial.activerecord.model import ActiveRecord, AsyncActiveRecord


class LifecycleUser(ActiveRecord):
    """One index: the chain is CREATE TABLE followed by CREATE INDEX."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "lifecycle_users"

    id: Optional[int] = None
    email: Annotated[Optional[str], UseIndex("ix_lifecycle_users_email")] = None


class AsyncLifecycleUser(AsyncActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "lifecycle_users"

    id: Optional[int] = None
    email: Annotated[Optional[str], UseIndex("ix_lifecycle_users_email")] = None


class _NonTransactionalSQLiteDialect(SQLiteDialect):
    """SQLite, but the backend reports non-transactional DDL."""

    def supports_transactional_ddl(self) -> bool:
        return False


def _sqlite_backend() -> SQLiteBackend:
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    return backend


def _tables(backend) -> set:
    rows = (
        backend.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'",
            options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
        ).data
        or []
    )
    return {row["name"] for row in rows if not row["name"].startswith("sqlite_")}


def _indexes(backend) -> set:
    rows = (
        backend.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'",
            options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
        ).data
        or []
    )
    return {row["name"] for row in rows if not row["name"].startswith("sqlite_")}


def _failing_tail(model, dialect, *, transactional: bool):
    """The model's real plan, plus one statement that cannot execute."""
    plan = model.migrator(dialect=dialect).create_table_plan()
    failing = CreateIndexStatement(
        dialect,
        index=Index(dialect, "ix_lifecycle_never"),
        table=Table(dialect, "lifecycle_no_such_table"),
        columns=["id"],
    )
    return replace(
        plan,
        statements=plan.statements + (failing,),
        steps=plan.steps + (TableStep(TableStepRole.INDEX, failing),),
        transactional_ddl=transactional,
        failure_policy=(FailurePolicy.ATOMIC if transactional else FailurePolicy.STOP_AND_REPORT),
        advisories=(
            ()
            if transactional
            else (
                TableAdvisory.NON_TRANSACTIONAL_CHAIN,
                TableAdvisory.EXTERNAL_INTERFERENCE,
                TableAdvisory.NO_SUCCESS_GUARANTEE,
            )
        ),
    )


# -- create: the chain, not one statement ------------------------------------


def test_create_table_runs_the_ordered_chain():
    backend = _sqlite_backend()
    try:
        result = LifecycleUser.migrator(backend=backend).create_table()

        assert result.operation is TableDDLOperation.CREATE
        assert result.plan.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.INDEX,
        )
        assert result.count == 2
        # SQLite answers transactional DDL, so the chain may be rolled back.
        assert result.failure_policy is FailurePolicy.ATOMIC
        assert result.advisories == ()

        assert "lifecycle_users" in _tables(backend)
        assert "ix_lifecycle_users_email" in _indexes(backend)
    finally:
        backend.disconnect()


def test_create_table_dry_run_renders_without_touching_the_database():
    backend = _sqlite_backend()
    try:
        result = LifecycleUser.migrator(backend=backend).create_table(dry_run=True)

        assert result.dry_run is True
        assert result.count == 2
        assert result.statements_sql()[0].startswith("CREATE TABLE")
        assert _tables(backend) == set()
        assert _indexes(backend) == set()
    finally:
        backend.disconnect()


def test_create_table_can_ask_for_if_not_exists():
    backend = _sqlite_backend()
    try:
        plan = LifecycleUser.migrator(backend=backend).create_table_plan(if_not_exists=True)
        assert "IF NOT EXISTS" in plan.statements[0].to_sql()[0]
        assert plan.table_name == "lifecycle_users"
    finally:
        backend.disconnect()


# -- drop: the reverse chain --------------------------------------------------


def test_drop_table_removes_the_table_and_reports_the_chain():
    backend = _sqlite_backend()
    try:
        LifecycleUser.migrator(backend=backend).create_table()
        result = LifecycleUser.migrator(backend=backend).drop_table()

        assert result.operation is TableDDLOperation.DROP
        assert result.plan.step_roles == (TableStepRole.TABLE,)
        assert result.failure_policy is FailurePolicy.ATOMIC
        assert "lifecycle_users" not in _tables(backend)
        assert "ix_lifecycle_users_email" not in _indexes(backend)
    finally:
        backend.disconnect()


def test_drop_table_dry_run_leaves_the_table_in_place():
    backend = _sqlite_backend()
    try:
        LifecycleUser.migrator(backend=backend).create_table()
        result = LifecycleUser.migrator(backend=backend).drop_table(dry_run=True)

        assert result.dry_run is True
        assert "lifecycle_users" in _tables(backend)
    finally:
        backend.disconnect()


# -- failure policy: atomic rollback, or stop and report ----------------------


def test_atomic_chain_rolls_back_when_a_later_step_fails():
    backend = _sqlite_backend()
    plan = _failing_tail(LifecycleUser, SQLiteDialect(), transactional=True)
    try:
        with pytest.raises(TableDDLExecutionError) as caught:
            TableDDLExecutor(backend).execute(plan)

        error = caught.value
        assert error.rolled_back is True
        assert error.executed == ()
        assert error.attempted == len(plan.statements)
        assert "rolled the chain back" in str(error)
        # The first statement ran and was undone with the failure.
        assert "lifecycle_users" not in _tables(backend)
    finally:
        backend.disconnect()


def test_non_transactional_chain_stops_and_reports_what_was_applied():
    backend = _sqlite_backend()
    plan = _failing_tail(LifecycleUser, _NonTransactionalSQLiteDialect(), transactional=False)
    assert plan.failure_policy is FailurePolicy.STOP_AND_REPORT
    assert TableAdvisory.NON_TRANSACTIONAL_CHAIN in plan.advisories
    try:
        with pytest.raises(TableDDLExecutionError) as caught:
            TableDDLExecutor(backend).execute(plan)

        error = caught.value
        assert error.rolled_back is False
        # The table and its standalone index ran; the third statement failed.
        assert len(error.executed) == 2
        assert "remain applied" in str(error)
        # The table is still there: the backend cannot roll it back.
        assert "lifecycle_users" in _tables(backend)
        assert "ix_lifecycle_users_email" in _indexes(backend)
    finally:
        backend.disconnect()


def test_execution_error_names_the_failed_step_role():
    dialect = SQLiteDialect()
    plan = LifecycleUser.migrator(dialect=dialect).create_table_plan()
    assert plan.step_roles[-1] is TableStepRole.INDEX
    assert [step.role for step in plan.steps] == list(plan.step_roles)


# -- one executor for the model and the migration context ---------------------


def test_migration_context_applies_the_same_plan():
    backend = _sqlite_backend()
    try:
        plan = LifecycleUser.migrator(backend=backend).create_table_plan()
        context = MigrationContext(backend)
        result = context.apply_plan(plan)

        assert result.count == len(plan.statements)
        assert "lifecycle_users" in _tables(backend)
    finally:
        backend.disconnect()


def test_migration_context_dry_run_records_the_plan():
    backend = _sqlite_backend()
    try:
        plan = LifecycleUser.migrator(backend=backend).create_table_plan()
        context = MigrationContext(backend, dry_run=True)
        result = context.apply_plan(plan)

        assert result.dry_run is True
        assert len(context.dry_run_sql) == len(plan.statements)
        assert _tables(backend) == set()
    finally:
        backend.disconnect()


# -- async parity -------------------------------------------------------------


async def test_async_create_table_dry_run_applies_nothing():
    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    try:
        result = await AsyncLifecycleUser.migrator(backend=backend).create_table(dry_run=True)
        assert result.dry_run is True
        assert result.count == 2
        assert not await backend.introspector.table_exists("lifecycle_users")
    finally:
        await backend.disconnect()


async def test_async_create_and_drop_run_the_same_chain():
    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    try:
        created = await AsyncLifecycleUser.migrator(backend=backend).create_table()
        assert created.operation is TableDDLOperation.CREATE
        assert created.plan.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.INDEX,
        )
        assert await backend.introspector.table_exists("lifecycle_users")

        dropped = await AsyncLifecycleUser.migrator(backend=backend).drop_table()
        assert dropped.operation is TableDDLOperation.DROP
        # The chain invalidates the introspector, so a cached "exists" cannot
        # survive the DROP.
        assert not await backend.introspector.table_exists("lifecycle_users")
    finally:
        await backend.disconnect()


async def test_async_atomic_chain_rolls_back_when_a_later_step_fails():
    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    plan = _failing_tail(AsyncLifecycleUser, SQLiteDialect(), transactional=True)
    try:
        with pytest.raises(TableDDLExecutionError) as caught:
            await AsyncTableDDLExecutor(backend).execute(plan)

        assert caught.value.rolled_back is True
        assert caught.value.executed == ()
        assert not await backend.introspector.table_exists("lifecycle_users")
    finally:
        await backend.disconnect()
