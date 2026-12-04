# tests/rhosocial/activerecord_test/feature/basic/dml/test_delete_plan_consumption.py
"""The delete path consumes the DML plan instead of always pre-reading."""

from datetime import datetime, timezone
from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.suggestion import (
    DMLReturningSuggestion,
    ReturningColumns,
    ReturningConsistency,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
)
from rhosocial.activerecord.base import DeletedRecordSnapshot, FieldProxy
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord

_CREATE_TABLE = (
    "CREATE TABLE delete_plan_record ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "value INTEGER"
    ")"
)


class DeletePlanRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "delete_plan_record"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str
    value: int = 0


@pytest.fixture
def plan_model(tmp_path):
    DeletePlanRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "delete_plan.db")), SQLiteBackend
    )
    DeletePlanRecord.backend().execute(_CREATE_TABLE)
    return DeletePlanRecord


def _make_record(model, name="row", value=1):
    record = model(name=name, value=value)
    record.save()
    return record


def test_single_delete_requests_returning_columns_when_the_plan_is_immediate(plan_model):
    record = _make_record(plan_model)
    backend = plan_model.backend()
    captured = {}
    original = backend.delete

    def spy(options):
        captured["returning_columns"] = options.returning_columns
        return original(options)

    backend.delete = spy
    record.delete(keep_snapshot=True)
    backend.delete = original

    assert captured["returning_columns"] is not None
    assert isinstance(record.deleted_snapshot, DeletedRecordSnapshot)
    assert record.deleted_snapshot.fields["name"] == "row"


def test_single_delete_pre_reads_when_the_plan_has_no_returning(plan_model):
    record = _make_record(plan_model)
    backend = plan_model.backend()
    # Pretend the server predates RETURNING; the DELETE itself is still valid.
    backend.dialect.version = (3, 34, 0)
    captured = {}
    original = backend.delete

    def spy(options):
        captured["returning_columns"] = options.returning_columns
        return original(options)

    backend.delete = spy
    record.delete(keep_snapshot=True)
    backend.delete = original

    assert captured["returning_columns"] is None
    assert record.deleted_snapshot is not None
    assert record.deleted_snapshot.fields["name"] == "row"


def test_bulk_delete_pre_reads_when_the_plan_has_no_returning(plan_model):
    records = [_make_record(plan_model, name=f"row-{index}", value=index) for index in range(3)]
    plan_model.backend().dialect.version = (3, 34, 0)

    affected = plan_model.bulk_delete(records, keep_snapshot=True)

    assert affected == 3
    assert all(isinstance(record.deleted_snapshot, DeletedRecordSnapshot) for record in records)
    assert [record.deleted_snapshot.fields["name"] for record in records] == [
        "row-0",
        "row-1",
        "row-2",
    ]


def test_a_stale_delete_with_returning_reports_zero(plan_model):
    record = _make_record(plan_model, name="gone")
    plan_model.find_one(record.id).delete()

    assert record.delete(keep_snapshot=True) == 0
    assert record.deleted_snapshot is None


def test_a_phantom_returned_row_is_not_a_deleted_row(plan_model):
    from rhosocial.activerecord.backend.result import QueryResult

    record = _make_record(plan_model, name="phantom")
    plan_model.find_one(record.id).delete()
    backend = plan_model.backend()
    original = backend.delete

    def phantom(options):
        # Firebird can return one all-NULL row for a DELETE that matched
        # nothing; the row must not be counted as a deletion.
        row = {field: None for field in plan_model._snapshot_field_names()}
        return QueryResult(data=[row], affected_rows=1)

    backend.delete = phantom
    try:
        affected = record.delete(keep_snapshot=True)
    finally:
        backend.delete = original

    assert affected == 0
    assert record.deleted_snapshot is None


def test_bulk_delete_ignores_phantom_rows(plan_model):
    from rhosocial.activerecord.backend.result import QueryResult

    records = [_make_record(plan_model, name=f"phantom-{index}") for index in range(3)]
    for record in records:
        plan_model.find_one(record.id).delete()
    backend = plan_model.backend()
    original = backend.delete

    def phantom(options):
        row = {field: None for field in plan_model._snapshot_field_names()}
        return QueryResult(data=[row for _ in records], affected_rows=len(records))

    backend.delete = phantom
    try:
        affected = plan_model.bulk_delete(records, keep_snapshot=True)
    finally:
        backend.delete = original

    assert affected == 0
    assert all(record.deleted_snapshot is None for record in records)


def test_a_locked_pre_read_does_not_add_a_row_limit(plan_model, monkeypatch):
    from rhosocial.activerecord.backend.suggestion import (
        DMLReturningSuggestion,
        FollowUpKeySource,
        FollowUpLock,
        FollowUpReadPlan,
        FollowUpTiming,
        ReturningColumns,
        ReturningConsistency,
        ReturningMechanism,
        ReturningResult,
        ReturningScope,
        ReturningValueType,
    )
    from rhosocial.activerecord.query.active_query import ActiveQuery

    record = _make_record(plan_model, name="locked")
    plan = DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        follow_up=FollowUpReadPlan(
            timing=FollowUpTiming.BEFORE_WRITE,
            key_source=FollowUpKeySource.PRIMARY_KEY,
            columns=ReturningColumns.ANY,
            scope=ReturningScope.SINGLE,
            consistency=ReturningConsistency.SAME_TRANSACTION,
            lock=FollowUpLock.ROW,
        ),
    )
    plan_model.backend().dialect.suggest_dml_returning = lambda request: plan

    def locked_read(self, *args, **kwargs):
        return self

    def no_limited_read(self):
        raise AssertionError("a locked read must not use .one() (it adds a row limit)")

    monkeypatch.setattr(ActiveQuery, "for_update", locked_read)
    monkeypatch.setattr(ActiveQuery, "one", no_limited_read)

    affected = record.delete(keep_snapshot=True)

    assert affected == 1
    assert record.deleted_snapshot is not None


def test_keep_snapshot_refuses_when_the_plan_has_no_read_back(plan_model):
    from rhosocial.activerecord.backend.suggestion import (
        DMLReturningSuggestion,
        ReturningColumns,
        ReturningConsistency,
        ReturningMechanism,
        ReturningResult,
        ReturningScope,
        ReturningValueType,
    )

    record = _make_record(plan_model, name="refused")
    plan = DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
    )
    plan_model.backend().dialect.suggest_dml_returning = lambda request: plan

    with pytest.raises(UnsupportedFeatureError, match="no way to hand"):
        record.delete(keep_snapshot=True)


def test_delete_refuses_a_non_writable_plan(plan_model):
    record = _make_record(plan_model)
    dialect = plan_model.backend().dialect

    def not_writable(request):
        return DMLReturningSuggestion(
            writable=False,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            value_type=ReturningValueType.NONE,
            scope=ReturningScope.NONE,
            consistency=ReturningConsistency.NONE,
        )

    dialect.suggest_dml_returning = not_writable
    with pytest.raises(UnsupportedFeatureError, match="not writable"):
        record.delete(keep_snapshot=True)


def test_bulk_delete_refuses_a_non_writable_plan(plan_model):
    records = [_make_record(plan_model, name=f"row-{index}") for index in range(2)]
    dialect = plan_model.backend().dialect

    def not_writable(request):
        return DMLReturningSuggestion(
            writable=False,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            value_type=ReturningValueType.NONE,
            scope=ReturningScope.NONE,
            consistency=ReturningConsistency.NONE,
        )

    dialect.suggest_dml_returning = not_writable
    with pytest.raises(UnsupportedFeatureError, match="not writable"):
        plan_model.bulk_delete(records, keep_snapshot=True)


def test_the_snapshot_builder_rejects_a_row_missing_a_field(plan_model):
    class Empty:
        pass

    record = _make_record(plan_model)
    with pytest.raises(UnsupportedFeatureError, match="does not carry field"):
        record._build_deleted_snapshot(Empty(), deleted_at=datetime.now(timezone.utc))


def test_the_snapshot_builder_rejects_a_mapping_missing_a_field(plan_model):
    record = _make_record(plan_model)
    with pytest.raises(UnsupportedFeatureError, match="does not carry field"):
        record._build_deleted_snapshot(
            {"id": record.id},
            deleted_at=datetime.now(timezone.utc),
        )


def test_the_snapshot_identity_reads_a_mapping_and_a_row(plan_model):
    class Row:
        id = 7

    record = _make_record(plan_model)
    assert record.__class__._snapshot_identity_of({"id": 7}) == (7,)
    assert record.__class__._snapshot_identity_of(Row()) == (7,)
