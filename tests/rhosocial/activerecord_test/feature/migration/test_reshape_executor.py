# tests/rhosocial/activerecord_test/feature/migration/test_reshape_executor.py
"""The reshape executor, driven against a real SQLite database.

SQLite answers the shadow route with a transactional swap, so a whole
reshape -- create staging, copy in batches, validate the row count, swap,
clean up -- actually runs here.  The failure tests refuse to pretend: a failed
copy keeps its checkpoint and never swaps, and a failed swap reports that no
live name changed.
"""

from typing import Optional

import pytest

from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    Parameter,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.suggestion import (
    ReshapeMode,
    ReshapeStrategy,
    TableReshapeRequest,
)
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.migration import (
    AsyncReshapeExecutor,
    InMemoryReshapeCheckpointStore,
    Migration,
    MigrationRunner,
    ReshapeExecutionError,
    ReshapeExecutor,
    ReshapePhase,
    ReshapePhaseStatus,
)


def _backend() -> SQLiteBackend:
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    backend.execute(
        "CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT)",
        options=ExecutionOptions(stmt_type=StatementType.DDL),
    )
    backend.execute(
        "INSERT INTO t (id, code) VALUES (1, 'a'), (2, 'b'), (3, 'c'), (4, 'd'), (5, 'e')",
        options=ExecutionOptions(stmt_type=StatementType.DML),
    )
    return backend


def _declaration(backend, staging: str, extra_column: bool = False):
    dialect = backend.dialect
    columns = [
        ColumnDefinition(
            dialect,
            "id",
            IntegerType(dialect),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))
            ],
        ),
        ColumnDefinition(dialect, "code", TextType(dialect)),
    ]
    if extra_column:
        columns.append(ColumnDefinition(dialect, "note", TextType(dialect)))
    return CreateTableStatement(dialect, Table(dialect, staging), columns)


def _request(backend, *, extra_column: bool = False, staging: str = "t__staging"):
    dialect = backend.dialect
    return TableReshapeRequest(
        mode=ReshapeMode.RESHAPE,
        sources=(Table(dialect, "t"),),
        targets=(Table(dialect, "t"),),
        target_declarations=(_declaration(backend, staging, extra_column),),
        staging_names=(staging,),
        backup_names=("t__backup",),
        column_mappings=((("id", "id"), ("code", "code")),),
    )


def _split_request(backend):
    dialect = backend.dialect
    mapping = (("id", "id"), ("code", "code"))
    return TableReshapeRequest(
        mode=ReshapeMode.SPLIT,
        sources=(Table(dialect, "t"),),
        targets=(Table(dialect, "ta"), Table(dialect, "tb")),
        target_declarations=(
            _declaration(backend, "ta__staging"),
            _declaration(backend, "tb__staging"),
        ),
        staging_names=("ta__staging", "tb__staging"),
        backup_names=("t__backup",),
        column_mappings=(mapping, mapping),
        split_rules=(
            ComparisonPredicate(
                dialect, "<=", Column(dialect, "id"), Parameter(dialect, 2)
            ),
            ComparisonPredicate(
                dialect, ">", Column(dialect, "id"), Parameter(dialect, 2)
            ),
        ),
    )


def _rows(backend, table: str):
    rows = (
        backend.execute(
            f"SELECT id, code FROM {table} ORDER BY id",
            options=ExecutionOptions(stmt_type=StatementType.DQL),
        ).data
        or []
    )
    return [(row["id"], row["code"]) for row in rows]


def _tables(backend) -> set:
    rows = (
        backend.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'",
            options=ExecutionOptions(stmt_type=StatementType.DQL),
        ).data
        or []
    )
    return {row["name"] for row in rows if not row["name"].startswith("sqlite_")}


def test_a_reshape_runs_every_phase_and_replaces_the_table():
    backend = _backend()
    try:
        executor = ReshapeExecutor(backend, batch_size=2, drop_backups=True)
        result = executor.reshape(_request(backend, extra_column=True))

        assert result.completed
        assert result.failed is None
        assert tuple(phase.phase for phase in result.phases) == tuple(
            phase for phase in ReshapePhase
        )
        assert _rows(backend, "t") == [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
        assert _tables(backend) == {"t"}
        columns = (
            backend.execute(
                "SELECT name FROM pragma_table_info('t')",
                options=ExecutionOptions(stmt_type=StatementType.DQL),
            ).data
            or []
        )
        assert [row["name"] for row in columns] == ["id", "code", "note"]
        copy = next(phase for phase in result.phases if phase.phase is ReshapePhase.COPY)
        # Five rows, two per batch: three INSERT ... SELECT batches.
        assert len(copy.executed) == 3
        assert copy.checkpoint == (5,)
    finally:
        backend.disconnect()


def test_a_split_copies_each_row_only_to_its_branch():
    backend = _backend()
    try:
        executor = ReshapeExecutor(backend, batch_size=2, drop_backups=True)
        result = executor.reshape(_split_request(backend))

        assert result.completed
        assert result.failed is None
        assert _rows(backend, "ta") == [(1, "a"), (2, "b")]
        assert _rows(backend, "tb") == [(3, "c"), (4, "d"), (5, "e")]
        assert _tables(backend) == {"ta", "tb"}
    finally:
        backend.disconnect()


def test_a_dry_run_renders_every_phase_and_writes_nothing():
    backend = _backend()
    try:
        executor = ReshapeExecutor(backend, batch_size=2)
        result = executor.reshape(_request(backend), dry_run=True)

        assert result.dry_run
        assert result.completed
        assert result.statements_sql()
        assert _tables(backend) == {"t"}
        assert _rows(backend, "t") == [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
        # The dry run renders the first copy batch but never sends it.
        assert any("INSERT INTO" in sql for sql in result.statements_sql())
    finally:
        backend.disconnect()


def test_a_copy_resumes_from_the_checkpoint():
    backend = _backend()
    try:
        store = InMemoryReshapeCheckpointStore()
        store.save("t->t__staging", (3,))
        # Counts are not comparable here: the seeded checkpoint claims rows the
        # empty staging table does not have; the test is about the resume key.
        executor = ReshapeExecutor(
            backend, batch_size=2, checkpoint_store=store, verify_counts=False
        )
        result = executor.reshape(_request(backend, staging="t__staging"))

        copy = next(phase for phase in result.phases if phase.phase is ReshapePhase.COPY)
        assert copy.checkpoint == (5,)
        # Rows 4 and 5 were copied after resuming from key 3; the swap then
        # renamed staging over t, so only the resumed rows remain.
        assert _rows(backend, "t") == [(4, "d"), (5, "e")]
    finally:
        backend.disconnect()


def test_a_failed_copy_keeps_its_checkpoint_and_never_swaps():
    backend = _backend()
    try:
        # The extra column is NOT NULL with no default and is not copied, so
        # the INSERT fails on the first batch.
        dialect = backend.dialect
        declaration = CreateTableStatement(
            dialect,
            Table(dialect, "t__staging"),
            (
                ColumnDefinition(
                    dialect,
                    "id",
                    IntegerType(dialect),
                    constraints=[
                        ColumnConstraint(
                            dialect, branch=ColumnPrimaryKeyConstraint(dialect)
                        )
                    ],
                ),
                ColumnDefinition(
                    dialect,
                    "mandatory",
                    TextType(dialect),
                    constraints=[
                        ColumnConstraint(
                            dialect, branch=ColumnNotNullConstraint(dialect)
                        )
                    ],
                ),
            ),
        )
        request = TableReshapeRequest(
            mode=ReshapeMode.RESHAPE,
            sources=(Table(dialect, "t"),),
            targets=(Table(dialect, "t"),),
            target_declarations=(declaration,),
            staging_names=("t__staging",),
            backup_names=("t__backup",),
            column_mappings=((("id", "id"),),),
        )
        executor = ReshapeExecutor(backend, batch_size=2)
        with pytest.raises(ReshapeExecutionError) as caught:
            executor.execute(executor.plan(request))

        result = caught.value.result
        failed = result.failed
        assert failed is not None
        assert failed.phase is ReshapePhase.COPY
        assert not result.partial
        assert "t__staging" in _tables(backend)
        assert "t__backup" not in _tables(backend)
        assert _rows(backend, "t") == [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
    finally:
        backend.disconnect()


def test_a_failed_swap_reports_that_no_live_name_changed():
    backend = _backend()
    try:
        backend.execute(
            "CREATE TABLE t__backup (id INTEGER PRIMARY KEY, code TEXT)",
            options=ExecutionOptions(stmt_type=StatementType.DDL),
        )
        executor = ReshapeExecutor(backend, batch_size=2)
        with pytest.raises(ReshapeExecutionError) as caught:
            executor.execute(executor.plan(_request(backend)))

        result = caught.value.result
        assert result.failed is not None
        assert result.failed.phase is ReshapePhase.SWAP
        assert not result.partial
        assert _rows(backend, "t") == [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
    finally:
        backend.disconnect()


def test_a_refused_plan_fails_preflight_with_its_reason():
    backend = _backend()
    try:
        dialect = backend.dialect
        request = TableReshapeRequest(
            mode=ReshapeMode.RESHAPE,
            sources=(Table(dialect, "t"),),
            targets=(Table(dialect, "t"),),
            target_declarations=(_declaration(backend, "t__staging"),),
            staging_names=("t__staging",),
            backup_names=("t__backup",),
            strategy=ReshapeStrategy.NATIVE,
        )
        executor = ReshapeExecutor(backend)
        with pytest.raises(ReshapeExecutionError) as caught:
            executor.execute(executor.plan(request))

        result = caught.value.result
        assert result.phases[0].phase is ReshapePhase.PREFLIGHT
        assert result.phases[0].status is ReshapePhaseStatus.FAILED
        assert "SQLite has no native structural rewrite" in result.phases[0].error
        assert "t__staging" not in _tables(backend)
    finally:
        backend.disconnect()


def test_phases_are_persisted_to_the_record_store():
    from rhosocial.activerecord.migration.record import (
        DatabaseMigrationRecordStore,
        decode_checkpoint,
    )

    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(backend)
        executor = ReshapeExecutor(
            backend, batch_size=2, phase_store=store, version="v1"
        )
        result = executor.reshape(_request(backend))

        phases = store.get_phases("v1")
        assert [entry.phase for entry in phases] == [
            phase.phase.value for phase in result.phases
        ]
        assert [entry.status for entry in phases] == [
            phase.status.value for phase in result.phases
        ]
        copy = next(entry for entry in phases if entry.phase == "copy")
        assert decode_checkpoint(copy.checkpoint) == (5,)
        assert copy.staging == "t__staging"
        assert copy.backup == "t__backup"
        assert copy.target == "t"
    finally:
        backend.disconnect()


def test_a_reshape_inside_a_migration_records_its_phases_under_the_version():
    from rhosocial.activerecord.migration.record import DatabaseMigrationRecordStore

    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(backend)
        migration = Migration(
            "v1",
            up=lambda ctx: ctx.reshape(_request(backend, extra_column=True)),
            down=lambda ctx: None,
        )

        group = MigrationRunner(backend).run([migration], store=store)

        assert group.applied == ["v1"]
        phases = store.get_phases("v1")
        assert [entry.phase for entry in phases] == [
            phase.value for phase in ReshapePhase
        ]
        assert all(entry.status in {"completed", "skipped"} for entry in phases)
        copy = next(entry for entry in phases if entry.phase == "copy")
        assert copy.status == "completed"
        assert _rows(backend, "t") == [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
    finally:
        backend.disconnect()


async def test_async_reshape_runs_the_same_phases():
    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    try:
        await backend.execute(
            "CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT)",
            options=ExecutionOptions(stmt_type=StatementType.DDL),
        )
        await backend.execute(
            "INSERT INTO t (id, code) VALUES (1, 'a'), (2, 'b'), (3, 'c')",
            options=ExecutionOptions(stmt_type=StatementType.DML),
        )
        executor = AsyncReshapeExecutor(backend, batch_size=2, drop_backups=True)
        result = await executor.reshape(_request(backend))

        assert result.completed
        assert tuple(phase.phase for phase in result.phases) == tuple(ReshapePhase)
        rows = (
            await backend.execute(
                "SELECT id, code FROM t ORDER BY id",
                options=ExecutionOptions(stmt_type=StatementType.DQL),
            )
        ).data or []
        assert [(row["id"], row["code"]) for row in rows] == [
            (1, "a"),
            (2, "b"),
            (3, "c"),
        ]
    finally:
        await backend.disconnect()


class ShapeV1(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "shape_rows"

    id: Optional[int] = None
    code: Optional[str] = None


class ShapeV2(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "shape_rows"

    id: Optional[int] = None
    code: Optional[str] = None
    note: Optional[str] = None


def test_a_model_reshape_goes_from_the_old_declaration_to_the_new_one():
    backend = _backend()
    try:
        ShapeV1.migrator(backend=backend).create_table()
        backend.execute(
            "INSERT INTO shape_rows (id, code) VALUES (1, 'a'), (2, 'b')",
            options=ExecutionOptions(stmt_type=StatementType.DML),
        )
        result = ShapeV2.migrator(backend=backend).reshape_from(
            ShapeV1,
            staging_name="shape_rows__staging",
            backup_name="shape_rows__backup",
            drop_backups=True,
        )
        assert result.completed
        columns = (
            backend.execute(
                "SELECT name FROM pragma_table_info('shape_rows')",
                options=ExecutionOptions(stmt_type=StatementType.DQL),
            ).data
            or []
        )
        assert [row["name"] for row in columns] == ["id", "code", "note"]
        rows = (
            backend.execute(
                "SELECT id, code FROM shape_rows ORDER BY id",
                options=ExecutionOptions(stmt_type=StatementType.DQL),
            ).data
            or []
        )
        assert [(row["id"], row["code"]) for row in rows] == [(1, "a"), (2, "b")]
    finally:
        backend.disconnect()


def test_the_migration_context_runs_a_reshape_in_dry_run():
    from rhosocial.activerecord.migration import MigrationContext

    backend = _backend()
    try:
        context = MigrationContext(backend, version="v1", dry_run=True)
        plan = context.plan_reshape(_request(backend))
        assert plan.is_actionable
        result = context.reshape(_request(backend))
        assert result.dry_run
        assert context.dry_run_sql
        assert _tables(backend) == {"t"}
    finally:
        backend.disconnect()


async def test_the_async_context_runs_a_reshape():
    from rhosocial.activerecord.migration import AsyncMigrationContext

    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    try:
        await backend.execute(
            "CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT)",
            options=ExecutionOptions(stmt_type=StatementType.DDL),
        )
        await backend.execute(
            "INSERT INTO t (id, code) VALUES (1, 'a'), (2, 'b')",
            options=ExecutionOptions(stmt_type=StatementType.DML),
        )
        context = AsyncMigrationContext(backend, version="v1")
        result = await context.reshape(_request(backend))
        assert result.completed
        rows = (
            await backend.execute(
                "SELECT id FROM t ORDER BY id",
                options=ExecutionOptions(stmt_type=StatementType.DQL),
            )
        ).data or []
        assert [row["id"] for row in rows] == [1, 2]
    finally:
        await backend.disconnect()
