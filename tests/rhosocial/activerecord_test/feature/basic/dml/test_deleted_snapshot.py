# tests/rhosocial/activerecord_test/feature/basic/dml/test_deleted_snapshot.py
"""Full-column, frozen snapshots of a successful delete."""

from dataclasses import FrozenInstanceError, is_dataclass
from datetime import timezone
from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.base import FieldProxy, DeletedRecordSnapshot
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord, AsyncActiveRecord

_CREATE_TABLE = (
    "CREATE TABLE snapshot_record ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "value INTEGER"
    ")"
)

_CREATE_ASYNC_TABLE = (
    "CREATE TABLE snapshot_async ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "value INTEGER"
    ")"
)


class SnapshotRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "snapshot_record"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str
    value: int = 0


class GeneratedSnapshotRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "snapshot_generated"

    __table_generated_columns__ = ("doubled",)

    c: ClassVar[FieldProxy] = FieldProxy()

    base: int
    doubled: int = 0


class AsyncSnapshotRecord(IntegerPKMixin, AsyncActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "snapshot_async"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str
    value: int = 0


@pytest.fixture
def snapshot_model(tmp_path):
    SnapshotRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "snapshot.db")), SQLiteBackend
    )
    SnapshotRecord.backend().execute(_CREATE_TABLE)
    return SnapshotRecord


@pytest.fixture
def generated_model(tmp_path):
    GeneratedSnapshotRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "generated.db")), SQLiteBackend
    )
    GeneratedSnapshotRecord.backend().execute(
        "CREATE TABLE snapshot_generated ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "base INTEGER NOT NULL, "
        "doubled INTEGER GENERATED ALWAYS AS (base * 2) STORED"
        ")"
    )
    return GeneratedSnapshotRecord


class TestSingleDeleteSnapshot:
    def test_successful_delete_keeps_a_full_row(self, snapshot_model):
        record = snapshot_model(name="first", value=7)
        record.save()

        affected = record.delete(keep_snapshot=True)

        assert affected == 1
        snapshot = record.deleted_snapshot
        assert isinstance(snapshot, DeletedRecordSnapshot)
        assert snapshot.model_name == "SnapshotRecord"
        assert snapshot.primary_key["id"] == record.deleted_snapshot.primary_key["id"]
        assert snapshot.fields["name"] == "first"
        assert snapshot.fields["value"] == 7
        assert snapshot.deleted_at.tzinfo == timezone.utc

    def test_snapshot_is_frozen(self, snapshot_model):
        record = snapshot_model(name="frozen")
        record.save()
        record.delete(keep_snapshot=True)

        snapshot = record.deleted_snapshot
        assert is_dataclass(snapshot)
        with pytest.raises(FrozenInstanceError):
            snapshot.deleted_at = snapshot.deleted_at
        with pytest.raises(TypeError):
            snapshot.fields["name"] = "changed"

    def test_no_row_means_no_snapshot(self, snapshot_model):
        record = snapshot_model(name="gone")
        record.save()
        snapshot_model.find_one(record.id).delete()

        assert record.delete(keep_snapshot=True) == 0
        assert record.deleted_snapshot is None

    def test_a_new_record_delete_leaves_no_snapshot(self, snapshot_model):
        record = snapshot_model(name="new")

        assert record.delete(keep_snapshot=True) == 0
        assert record.deleted_snapshot is None

    def test_save_after_delete_clears_the_snapshot_and_inserts_again(self, snapshot_model):
        record = snapshot_model(name="before", value=1)
        record.save()
        record.delete(keep_snapshot=True)
        old_id = record.deleted_snapshot.primary_key["id"]

        record.name = "after"
        record.value = 2
        record.save()

        assert record.id is not None
        assert record.id != old_id
        assert record.deleted_snapshot is None


class TestBulkDeleteSnapshot:
    def test_every_record_keeps_its_own_snapshot(self, snapshot_model):
        records = [snapshot_model(name=f"user-{index}", value=index) for index in range(3)]
        for record in records:
            record.save()

        affected = snapshot_model.bulk_delete(records, keep_snapshot=True)

        assert affected == 3
        snapshots = [record.deleted_snapshot for record in records]
        assert all(isinstance(snapshot, DeletedRecordSnapshot) for snapshot in snapshots)
        assert len({snapshot.deleted_at for snapshot in snapshots}) == 1
        assert [snapshot.fields["name"] for snapshot in snapshots] == [
            "user-0",
            "user-1",
            "user-2",
        ]

    def test_partial_batch_does_not_claim_unconfirmed_snapshots(self, snapshot_model):
        records = [snapshot_model(name=f"user-{index}") for index in range(3)]
        for record in records:
            record.save()
        snapshot_model.find_one(records[0].id).delete()

        affected = snapshot_model.bulk_delete(records, keep_snapshot=True)

        assert affected == 2
        assert all(record.deleted_snapshot is None for record in records)


class TestGeneratedColumnSnapshot:
    def test_snapshot_includes_a_stored_generated_column(self, generated_model):
        record = generated_model(base=5)
        record.save()

        record.delete(keep_snapshot=True)

        snapshot = record.deleted_snapshot
        assert snapshot is not None
        assert snapshot.fields["base"] == 5
        assert snapshot.fields["doubled"] == 10


class TestAsyncDeleteSnapshot:
    @pytest.mark.asyncio
    async def test_async_delete_keeps_a_full_row(self, tmp_path):
        await AsyncSnapshotRecord.configure(
            SQLiteConnectionConfig(database=str(tmp_path / "async_snapshot.db")),
            AsyncSQLiteBackend,
        )
        await AsyncSnapshotRecord.backend().execute(_CREATE_ASYNC_TABLE)
        try:
            record = AsyncSnapshotRecord(name="async", value=9)
            await record.save()
            affected = await record.delete(keep_snapshot=True)

            assert affected == 1
            snapshot = record.deleted_snapshot
            assert snapshot is not None
            assert snapshot.fields["name"] == "async"
            assert snapshot.fields["value"] == 9
        finally:
            await AsyncSnapshotRecord.backend().disconnect()
