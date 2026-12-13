# tests/rhosocial/activerecord_test/feature/migration/test_ar_migration_runner.py
"""Contracts for the ActiveRecord-layer migration runner and context.

Verifies the closed loop: a user's up/down logic calls ctx.apply(...) with
expressions, dry-run renders without executing, a real run executes and records,
DOWN reverses + clears, and backend suggestions are reachable from the context.
No backend migration runtime system is involved.
"""

import pytest
from support.partition_requests import request_for

from datetime import datetime, timezone

from rhosocial.activerecord.backend.suggestion import PartitionStrategy
from rhosocial.activerecord.migration import (
    AsyncMigration,
    AsyncMigrationContext,
    AsyncMigrationRunner,
    InMemoryMigrationRecordStore,
    IrreversibleMigrationError,
    Migration,
    MigrationAlreadyAppliedError,
    MigrationConfirmationRequired,
    MigrationContext,
    MigrationDependencyError,
    MigrationError,
    MigrationNotAppliedError,
    MigrationRunner,
)


def _range_strategy():
    return PartitionStrategy.RANGE


class FakeExpr:
    """Minimal expression node (to_sql only)."""

    def __init__(self, sql):
        self.sql = sql

    def to_sql(self):
        return self.sql, ()


class FakeBackend:
    """Records executed SQL without a real database."""

    def __init__(self):
        self.executed = []

    def execute(self, sql, params=None, options=None):
        self.executed.append((sql, params, options))


def _migration(version, up_sql, down_sql, deps=()):
    def up(ctx):
        ctx.apply([FakeExpr(s) for s in up_sql])

    def down(ctx):
        ctx.apply([FakeExpr(s) for s in down_sql])

    return Migration(version, up, down, tuple(deps))


def test_context_apply_dry_run_renders_without_executing():
    backend = FakeBackend()
    ctx = MigrationContext(backend, dry_run=True, version="v1")
    n = ctx.apply(FakeExpr("CREATE TABLE a"), FakeExpr("CREATE TABLE b"))
    assert n == 2
    assert [sql for sql, _ in ctx.dry_run_sql] == ["CREATE TABLE a", "CREATE TABLE b"]
    assert backend.executed == []


def test_context_apply_real_executes():
    backend = FakeBackend()
    ctx = MigrationContext(backend)
    n = ctx.apply(FakeExpr("ALTER TABLE a ADD COLUMN x INT"))
    assert n == 1
    assert backend.executed[0][0] == "ALTER TABLE a ADD COLUMN x INT"
    assert ctx.dry_run_sql == []


def test_context_exposes_one_partition_maintenance_suggestion():
    ctx = MigrationContext(FakeBackend())
    names = [n for n in dir(ctx) if n.startswith("suggest_partition_")]
    # One family accessor plus its *_raw counterpart; the migration-time
    # partition-scheme change accessor is a separate intent.
    assert hasattr(ctx, "suggest_partition_scheme_change")
    assert "suggest_partition_maintenance" in names
    assert "suggest_partition_maintenance_raw" in names
    assert set(names) == {
        "suggest_partition_maintenance",
        "suggest_partition_maintenance_raw",
        "suggest_partition_scheme_change",
    }
    # FakeBackend has no dialect/protocol -> no actionable answer.
    request = request_for("add", _range_strategy())
    assert ctx.suggest_partition_maintenance(request) is None
    assert ctx.apply(ctx.suggest_partition_maintenance(request)) == 0
    # The raw counterpart reports the structural skip, not an absent value.
    raw = ctx.suggest_partition_maintenance_raw(request)
    assert raw.implemented is False
    assert raw.answer is None


def test_runner_up_records_and_down_reverses_and_clears():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    migs = [_migration("v1", ["UP1"], ["DOWN1"]), _migration("v2", ["UP2"], ["DOWN2"])]

    up = runner.run(migs, store=store)
    assert up.versions == ["v1", "v2"]
    assert up.applied == ["v1", "v2"]
    assert store.get_applied() == ["v1", "v2"]
    assert [s for s, _, _ in backend.executed] == ["UP1", "UP2"]

    # runner reverses DOWN itself; pass the original (UP) order
    down = runner.run(migs, direction="down", store=store)
    assert down.versions == ["v2", "v1"]
    assert down.rolled_back == ["v2", "v1"]
    assert store.get_applied() == []


def test_runner_dry_run_applies_nothing_and_no_records():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    result = runner.run([_migration("v1", ["UP1"], ["DOWN1"])], store=store, dry_run=True)
    assert result.dry_run is True
    assert backend.executed == []
    assert store.get_applied() == []
    assert result.results[0].dry_run_sql == [("UP1", ())]


def _irreversible_migration(version="v1"):
    def up(ctx):
        ctx.apply([FakeExpr("CREATE TABLE t")])
        ctx.mark_irreversible("drops rows")
        ctx.apply([FakeExpr("DROP TABLE t")])

    def down(ctx):
        ctx.mark_irreversible("cannot restore the dropped rows")

    return Migration(version, up, down)


def test_an_irreversible_migration_needs_confirmation():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()

    with pytest.raises(MigrationConfirmationRequired) as caught:
        runner.run([_irreversible_migration()], store=store)

    assert "drops rows" in str(caught.value)
    # The probe is a dry run: nothing was executed or recorded.
    assert backend.executed == []
    assert store.get_applied() == []


def test_allow_irreversible_runs_the_migration():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()

    result = runner.run(
        [_irreversible_migration()], store=store, allow_irreversible=True
    )

    assert result.applied == ["v1"]
    assert [sql for sql, _, _ in backend.executed] == [
        "CREATE TABLE t",
        "DROP TABLE t",
    ]


def test_a_down_that_declares_irreversibility_is_not_recorded_as_rolled_back():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    runner.run([_irreversible_migration()], store=store, allow_irreversible=True)

    with pytest.raises(IrreversibleMigrationError):
        runner.run([_irreversible_migration()], direction="down", store=store)

    assert store.get_applied() == ["v1"]


def test_a_chain_runs_each_adjacent_step_in_order():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    chain = [
        _migration("v1", ["UP1"], ["DOWN1"]),
        Migration(
            "v2",
            lambda ctx: ctx.apply([FakeExpr("UP2")]),
            lambda ctx: None,
            from_version="v1",
        ),
        Migration(
            "v3",
            lambda ctx: ctx.apply([FakeExpr("UP3")]),
            lambda ctx: None,
            from_version="v2",
        ),
    ]

    result = runner.run(chain, store=store)

    assert result.applied == ["v1", "v2", "v3"]
    assert [sql for sql, _, _ in backend.executed] == ["UP1", "UP2", "UP3"]


def test_a_step_declared_from_another_state_is_refused():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()

    with pytest.raises(MigrationDependencyError):
        runner.run(
            [
                _migration("v1", ["UP1"], ["DOWN1"]),
                Migration(
                    "v3",
                    lambda ctx: None,
                    lambda ctx: None,
                    from_version="v2",
                ),
            ],
            store=store,
        )
    assert backend.executed == []


def test_the_file_record_store_survives_a_reload(tmp_path):
    from rhosocial.activerecord.migration import (
        FileMigrationRecordStore,
        MigrationRecord,
    )

    path = tmp_path / "migrations.json"
    store = FileMigrationRecordStore(path)
    store.record(MigrationRecord("v1", "up", datetime.now(timezone.utc)))
    store.record(MigrationRecord("v2", "up", datetime.now(timezone.utc)))
    store.record(MigrationRecord("v2", "down", datetime.now(timezone.utc)))

    assert store.get_applied() == ["v1"]
    assert FileMigrationRecordStore(path).get_applied() == ["v1"]


def test_runner_dependency_and_duplicate_guards():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    with pytest.raises(MigrationDependencyError):
        runner.run([_migration("v2", ["UP2"], ["DOWN2"], deps=("v1",))], store=store)
    with pytest.raises(MigrationError):
        runner.run(
            [_migration("v1", ["UP1"], ["D1"]), _migration("v1", ["UP1"], ["D1"])],
            store=store,
        )


def test_runner_guards_on_unapplied_down():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    with pytest.raises(MigrationNotAppliedError):
        runner.run(
            [_migration("v9", ["UP9"], ["DOWN9"])],
            direction="down",
            store=InMemoryMigrationRecordStore(),
        )


def test_runner_guards_on_already_applied():
    backend = FakeBackend()
    runner = MigrationRunner(backend)
    store = InMemoryMigrationRecordStore()
    runner.run([_migration("v1", ["UP1"], ["D1"])], store=store)
    with pytest.raises(MigrationAlreadyAppliedError):
        runner.run([_migration("v1", ["UP1"], ["D1"])], store=store)


class AsyncFakeBackend:
    def __init__(self):
        self.executed = []

    async def execute(self, sql, params=None, options=None):
        self.executed.append((sql, params, options))


@pytest.mark.asyncio
async def test_async_runner_parity_with_sync():
    """AsyncMigrationRunner mirrors sync: up records, down reverses + clears."""
    backend = AsyncFakeBackend()
    runner = AsyncMigrationRunner(backend)

    async def up1(ctx):
        await ctx.apply([FakeExpr("UP1")])

    async def down1(ctx):
        await ctx.apply([FakeExpr("DOWN1")])

    async def up2(ctx):
        await ctx.apply([FakeExpr("UP2")])

    async def down2(ctx):
        await ctx.apply([FakeExpr("DOWN2")])

    migs = [AsyncMigration("v1", up1, down1), AsyncMigration("v2", up2, down2)]
    store = InMemoryMigrationRecordStore()
    up = await runner.run(migs, store=store)
    assert up.applied == ["v1", "v2"]
    assert [s for s, _, _ in backend.executed] == ["UP1", "UP2"]
    down = await runner.run(migs, direction="down", store=store)
    assert down.rolled_back == ["v2", "v1"]
    assert store.get_applied() == []


@pytest.mark.asyncio
async def test_async_context_dry_run_renders_without_executing():
    backend = AsyncFakeBackend()
    ctx = AsyncMigrationContext(backend, dry_run=True, version="v1")
    n = await ctx.apply(FakeExpr("CREATE TABLE a"))
    assert n == 1
    assert ctx.dry_run_sql == [("CREATE TABLE a", ())]
    assert backend.executed == []
