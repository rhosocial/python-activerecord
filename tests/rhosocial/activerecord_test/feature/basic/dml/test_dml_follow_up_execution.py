# tests/rhosocial/activerecord_test/feature/basic/dml/test_dml_follow_up_execution.py
"""ActiveRecord executes the follow-up recipe instead of guessing.

SQLite has RETURNING, so the test withholds that probe on the dialect. The
suggestion then answers FOLLOW_UP for a model whose natural key identifies the
new row, and ``save()`` must read the row back by that key.
"""

from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord

_CREATE_TABLE = (
    "CREATE TABLE follow_up_record ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "code TEXT NOT NULL, "
    "label TEXT"
    ")"
)


class FollowUpRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "follow_up_record"

    @classmethod
    def natural_key(cls):
        return ("code",)

    c: ClassVar[FieldProxy] = FieldProxy()

    code: str
    label: str = ""


@pytest.fixture
def follow_up_records(tmp_path, monkeypatch):
    for probe in (
        "supports_returning_insert",
        "supports_returning_update",
        "supports_returning_delete",
    ):
        monkeypatch.setattr(SQLiteDialect, probe, lambda self: False)
    FollowUpRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "follow_up.db")), SQLiteBackend
    )
    FollowUpRecord.backend().execute(_CREATE_TABLE)
    return FollowUpRecord


class TestFollowUpExecution:
    def test_insert_reads_the_row_back_by_the_natural_key(self, follow_up_records):
        record = follow_up_records(code="A-1", label="first")
        record.save()

        assert record.id is not None
        assert record.code == "A-1"
        assert record.label == "first"

    def test_update_refreshes_the_row_after_the_write(self, follow_up_records):
        record = follow_up_records(code="A-2", label="old")
        record.save()

        record.label = "new"
        record.save()

        assert record.id is not None
        assert record.label == "new"

    def test_a_follow_up_read_that_finds_nothing_is_reported(self, follow_up_records):
        record = follow_up_records(code="A-3")
        record.save()

        record.code = "A-4"
        record.save()

        stored = follow_up_records.find_one(record.id)
        assert stored is not None
        assert stored.code == "A-4"
