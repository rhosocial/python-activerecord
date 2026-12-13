# tests/rhosocial/activerecord_test/feature/query/core/test_for_update_gates.py
"""FOR UPDATE modifiers are refused where the dialect lacks them.

The checks run when the clause is requested, not when the statement is rendered
or sent: the caller still holds the choice at that point.
"""

from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord


class GateRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "gate_record"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str


@pytest.fixture
def gate_model(tmp_path):
    GateRecord.configure(SQLiteConnectionConfig(database=str(tmp_path / "gate.db")), SQLiteBackend)
    backend = GateRecord.backend()
    backend.connect()
    yield GateRecord, backend


def _dialect(backend):
    return backend.dialect


def test_nowait_is_refused_before_rendering(gate_model, monkeypatch):
    model, backend = gate_model
    dialect = _dialect(backend)
    monkeypatch.setattr(dialect, "supports_for_update", lambda: True)
    monkeypatch.setattr(dialect, "supports_for_update_nowait", lambda: False)

    with pytest.raises(UnsupportedFeatureError, match="NOWAIT"):
        model.query().for_update(nowait=True)


def test_skip_locked_is_refused_before_rendering(gate_model, monkeypatch):
    model, backend = gate_model
    dialect = _dialect(backend)
    monkeypatch.setattr(dialect, "supports_for_update", lambda: True)
    monkeypatch.setattr(dialect, "supports_for_update_skip_locked", lambda: False)

    with pytest.raises(UnsupportedFeatureError, match="SKIP LOCKED"):
        model.query().for_update(skip_locked=True)


def test_of_columns_is_refused_where_of_is_not_supported(gate_model, monkeypatch):
    model, backend = gate_model
    dialect = _dialect(backend)
    monkeypatch.setattr(dialect, "supports_for_update", lambda: True)
    monkeypatch.setattr(dialect, "supports_for_update_of", lambda: False)

    with pytest.raises(UnsupportedFeatureError, match="FOR UPDATE OF"):
        model.query().for_update(of_columns=["id"])


def test_mutually_exclusive_modifiers_are_refused_first(gate_model, monkeypatch):
    model, backend = gate_model
    dialect = _dialect(backend)
    monkeypatch.setattr(dialect, "supports_for_update", lambda: True)

    with pytest.raises(ValueError, match="mutually exclusive"):
        model.query().for_update(nowait=True, skip_locked=True)


def test_supported_modifiers_build_the_clause(gate_model, monkeypatch):
    model, backend = gate_model
    dialect = _dialect(backend)
    monkeypatch.setattr(dialect, "supports_for_update", lambda: True)
    monkeypatch.setattr(dialect, "supports_for_update_nowait", lambda: True)
    monkeypatch.setattr(dialect, "supports_for_update_of", lambda: True)

    query = model.query().for_update(nowait=True, of_columns=["id"])
    sql, params = query._for_update_clause.to_sql()
    assert "NOWAIT" in sql
    assert "OF" in sql
    assert params == ()
