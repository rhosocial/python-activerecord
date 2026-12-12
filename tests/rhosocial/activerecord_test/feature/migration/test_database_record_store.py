# tests/rhosocial/activerecord_test/feature/migration/test_database_record_store.py
"""The database-backed migration record store, on a real SQLite database.

The store builds its tables and rows from core expressions, so these tests
also pin that no raw SQL or backend name leaks into it: changing the table
names is a constructor argument, and a second store over the same database
reads back what the first wrote.
"""

from datetime import datetime
from decimal import Decimal

from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.migration.record import (
    AsyncDatabaseMigrationRecordStore,
    DatabaseMigrationRecordStore,
    MigrationPhaseRecord,
    MigrationRecord,
    decode_checkpoint,
    encode_checkpoint,
)


def _backend() -> SQLiteBackend:
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    return backend


def test_a_checkpoint_survives_a_round_trip_with_its_types():
    values = (7, "abc", None, datetime(2026, 12, 12, 8, 30), Decimal("12.50"))
    decoded = decode_checkpoint(encode_checkpoint(values))
    assert decoded == values
    assert isinstance(decoded[3], datetime)
    assert isinstance(decoded[4], Decimal)
    assert encode_checkpoint(None) is None
    assert decode_checkpoint(None) is None


def test_records_are_persisted_and_read_back_by_a_second_store():
    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(backend)
        store.record(MigrationRecord("v1", "up", datetime(2026, 1, 1)))
        assert store.is_applied("v1")

        again = DatabaseMigrationRecordStore(backend)
        assert again.get_applied() == ["v1"]

        again.record(MigrationRecord("v1", "down", datetime(2026, 1, 2)))
        assert not again.is_applied("v1")
    finally:
        backend.disconnect()


def test_a_failed_record_does_not_mark_the_version_applied():
    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(backend)
        store.record(
            MigrationRecord("v1", "up", datetime(2026, 1, 1), success=False, error_message="boom")
        )
        assert store.get_applied() == []
    finally:
        backend.disconnect()


def test_phases_round_trip_with_their_checkpoint():
    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(backend)
        checkpoint = encode_checkpoint((5,))
        store.record_phase(
            MigrationPhaseRecord(
                version="v1",
                phase="copy",
                status="completed",
                target="t",
                checkpoint=checkpoint,
                staging="t__staging",
                backup="t__backup",
                recorded_at=datetime(2026, 1, 1),
            )
        )
        store.record_phase(
            MigrationPhaseRecord(
                version="v1",
                phase="swap",
                status="failed",
                error_message="window open",
                recorded_at=datetime(2026, 1, 2),
            )
        )
        store.record_phase(
            MigrationPhaseRecord(
                version="v2",
                phase="copy",
                status="completed",
                recorded_at=datetime(2026, 1, 3),
            )
        )

        phases = store.get_phases("v1")
        assert [entry.phase for entry in phases] == ["copy", "swap"]
        assert phases[0].staging == "t__staging"
        assert phases[0].backup == "t__backup"
        assert decode_checkpoint(phases[0].checkpoint) == (5,)
        assert phases[1].status == "failed"
        assert phases[1].error_message == "window open"
        assert [entry.version for entry in store.get_phases("v2")] == ["v2"]
    finally:
        backend.disconnect()


def test_table_names_are_configurable():
    backend = _backend()
    try:
        store = DatabaseMigrationRecordStore(
            backend,
            records_table="my_records",
            phases_table="my_phases",
        )
        store.record(MigrationRecord("v1", "up", datetime(2026, 1, 1)))
        assert store.get_applied() == ["v1"]
        assert backend.introspector.table_exists("my_records")
        assert backend.introspector.table_exists("my_phases")
        assert not backend.introspector.table_exists("rhosocial_migration_records")
    finally:
        backend.disconnect()


async def test_the_async_store_records_and_reads_back():
    backend = AsyncSQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    await backend.connect()
    try:
        store = AsyncDatabaseMigrationRecordStore(backend)
        await store.aensure_tables()
        await store.arecord(MigrationRecord("v1", "up", datetime(2026, 1, 1)))
        assert await store.ais_applied("v1")
        await store.arecord_phase(
            MigrationPhaseRecord(
                version="v1",
                phase="copy",
                status="completed",
                checkpoint=encode_checkpoint((3,)),
                recorded_at=datetime(2026, 1, 1),
            )
        )
        phases = await store.aget_phases("v1")
        assert [entry.phase for entry in phases] == ["copy"]
        assert decode_checkpoint(phases[0].checkpoint) == (3,)
    finally:
        await backend.disconnect()
