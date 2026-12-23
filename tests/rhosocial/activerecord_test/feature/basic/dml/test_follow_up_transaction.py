# tests/rhosocial/activerecord_test/feature/basic/dml/test_follow_up_transaction.py
"""A follow-up read shares the write's transaction."""

from contextlib import contextmanager
from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.model import ActiveRecord

_CREATE_TABLE = (
    "CREATE TABLE follow_up_tx ("
    "code TEXT PRIMARY KEY, "
    "value INTEGER"
    ")"
)


class FollowUpRecord(ActiveRecord):
    __primary_key__ = ("code",)

    @classmethod
    def table_name(cls) -> str:
        return "follow_up_tx"

    c: ClassVar[FieldProxy] = FieldProxy()

    code: str
    value: int = 0


@pytest.fixture
def tx_model(tmp_path):
    FollowUpRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "follow_up_tx.db")), SQLiteBackend
    )
    FollowUpRecord.backend().execute(_CREATE_TABLE)
    # Pretend the server predates RETURNING so the answer is a follow-up read.
    FollowUpRecord.backend().dialect.version = (3, 34, 0)
    return FollowUpRecord


def test_a_follow_up_save_opens_one_transaction(tx_model, monkeypatch):
    backend = tx_model.backend()
    calls = {"enter": 0, "exit": 0}
    original = backend.transaction

    @contextmanager
    def counting_transaction(isolation_level=None):
        calls["enter"] += 1
        try:
            with original(isolation_level=isolation_level):
                yield
        finally:
            calls["exit"] += 1

    monkeypatch.setattr(backend, "transaction", counting_transaction)

    record = tx_model(code="k1", value=1)
    record.save()

    assert calls["enter"] == 1
    assert calls["exit"] == 1
    assert record.value == 1


def test_a_follow_up_save_reuses_an_active_transaction(tx_model):
    backend = tx_model.backend()
    record = tx_model(code="k2", value=2)
    with backend.transaction():
        record.save()
    assert record.value == 2
