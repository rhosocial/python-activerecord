# tests/rhosocial/activerecord_test/feature/backend/core/test_batch_limits.py
"""A batch is capped by what the backend says one statement can carry.

The policy lives on the suggestion value and the mixed-in sizing method, so the
same arithmetic serves bulk create/update/delete and the expression batch
executor. No module-level helper carries it.
"""

from types import SimpleNamespace
from typing import ClassVar

import pytest

from rhosocial.activerecord.backend.base.batch_execution import (
    DEFAULT_BATCH_SIZE,
    _BatchExecutionSizeMixin,
)
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import BatchLimitsSuggestion
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.base.bulk_operations import BulkOperationsMixin
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord


class TestSuggestionValue:
    def test_no_limits_answers_none(self):
        limits = BatchLimitsSuggestion()
        assert limits.rows_per_batch(3) is None
        assert limits.default_batch_size(100) == 100

    def test_the_smallest_declared_limit_wins(self):
        limits = BatchLimitsSuggestion(max_rows=5, max_parameters=100, default_rows=10)
        assert limits.rows_per_batch(3) == 5
        assert limits.rows_per_batch(50) == 2  # 100 // 50 = 2
        assert limits.default_batch_size(100) == 5

    def test_sql_length_defaults_to_none(self):
        """No length is stateable by default: the value only carries what a
        backend can declare statically."""
        assert BatchLimitsSuggestion().max_sql_length is None

    def test_a_declared_length_must_be_a_length(self):
        """Unlike the count dimensions, 0 has no meaning for rendered text."""
        assert BatchLimitsSuggestion(max_sql_length=1).max_sql_length == 1
        for bad in (0, -1):
            with pytest.raises(ValueError, match="max_sql_length"):
                BatchLimitsSuggestion(max_sql_length=bad)

    def test_the_count_dimensions_keep_their_zero_meaning(self):
        """A 0 parameter budget is the legitimate "one row already exceeds"
        answer; the new invariant does not touch it."""
        limits = BatchLimitsSuggestion(max_parameters=0)
        assert limits.rows_per_batch(3) == 0

    def test_no_parameters_means_only_the_row_limits_apply(self):
        limits = BatchLimitsSuggestion(max_parameters=100)
        assert limits.rows_per_batch(0) is None

    def test_the_preferred_default_is_capped_by_the_row_limit(self):
        limits = BatchLimitsSuggestion(max_rows=4, default_rows=20)
        assert limits.default_batch_size(100) == 4

    def test_a_row_that_exceeds_the_budget_answers_zero(self):
        limits = BatchLimitsSuggestion(max_parameters=10)
        assert limits.rows_per_batch(11) == 0


class _SizingModel(BulkOperationsMixin):
    dialect = None

    @classmethod
    def backend(cls):
        return SimpleNamespace(dialect=cls.dialect)


class _Executor(_BatchExecutionSizeMixin):
    def __init__(self, dialect):
        self.dialect = dialect


class _LimitsDialect:
    def __init__(self, limits):
        self._limits = limits

    def suggest_batch_limits(self, request=None):
        return self._limits


class TestSizingPolicy:
    def test_the_callers_size_wins(self):
        model = type(
            "_Caller",
            (_SizingModel,),
            {"dialect": _LimitsDialect(BatchLimitsSuggestion(max_rows=4))},
        )
        assert model._effective_batch_size(10, 3) == 10

    def test_a_backend_without_the_suggestion_keeps_one_statement(self):
        model = type("_Plain", (_SizingModel,), {"dialect": object()})
        assert model._effective_batch_size(None, 3) is None

    def test_the_suggestion_caps_the_batch(self):
        model = type(
            "_Capped",
            (_SizingModel,),
            {"dialect": _LimitsDialect(BatchLimitsSuggestion(max_rows=5, max_parameters=100))},
        )
        assert model._effective_batch_size(None, 3) == 5

    def test_a_row_above_the_parameter_budget_is_refused(self):
        model = type(
            "_TooWide",
            (_SizingModel,),
            {"dialect": _LimitsDialect(BatchLimitsSuggestion(max_parameters=10))},
        )
        with pytest.raises(UnsupportedFeatureError, match="one row needs 11 parameters"):
            model._effective_batch_size(None, 11)

    def test_the_executor_default_uses_the_preferred_size(self):
        executor = _Executor(_LimitsDialect(BatchLimitsSuggestion(default_rows=50)))
        assert executor._default_batch_size() == 50

    def test_the_executor_default_falls_back_to_one_hundred(self):
        executor = _Executor(object())
        assert executor._default_batch_size() == DEFAULT_BATCH_SIZE


class TestSQLiteLimits:
    def test_the_variable_budget_tracks_the_documented_threshold(self):
        dialect = SQLiteDialect()
        assert dialect.suggest_batch_limits().max_parameters == 32766

    def test_the_rendered_length_is_the_documented_default(self):
        """SQLITE_MAX_LENGTH's default -- the dimension a literal IN list
        answers to, since it binds no parameter (locally measured: 60000
        literals run while the 32767th bound variable is refused)."""
        dialect = SQLiteDialect()
        assert dialect.suggest_batch_limits().max_sql_length == 1_000_000_000

        dialect.version = (3, 31, 0)
        assert dialect.suggest_batch_limits().max_parameters == 999


_CREATE_TABLE = (
    "CREATE TABLE batch_limits_record ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "value INTEGER"
    ")"
)


class BatchLimitsRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "batch_limits_record"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str
    value: int = 0


@pytest.fixture
def limits_model(tmp_path):
    BatchLimitsRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "batch_limits.db")), SQLiteBackend
    )
    BatchLimitsRecord.backend().execute(_CREATE_TABLE)
    return BatchLimitsRecord


def _stub_limits(monkeypatch, model, limits):
    monkeypatch.setattr(
        type(model.backend().dialect),
        "suggest_batch_limits",
        lambda self, request=None: limits,
    )


class TestBulkCreateChunking:
    def test_rows_are_chunked_at_the_parameter_limit(self, limits_model, monkeypatch):
        _stub_limits(monkeypatch, limits_model, BatchLimitsSuggestion(max_parameters=99))

        calls = []
        backend = limits_model.backend()
        original = backend.bulk_insert

        def counting(options):
            calls.append(len(options.rows))
            return original(options)

        monkeypatch.setattr(backend, "bulk_insert", counting)

        records = [limits_model(name=f"row-{i}", value=i) for i in range(100)]
        limits_model.bulk_create(records)

        # Two columns per row (the generated id is not sent), 99 parameters:
        # 49 rows per statement.
        assert calls == [49, 49, 2]
        assert all(record.id is not None for record in records)


class TestBulkDeleteChunking:
    def test_chunks_keep_one_snapshot_per_record(self, limits_model, monkeypatch):
        _stub_limits(monkeypatch, limits_model, BatchLimitsSuggestion(max_parameters=2))

        backend = limits_model.backend()
        calls = []
        original = backend.delete

        def counting(options):
            calls.append(1)
            return original(options)

        monkeypatch.setattr(backend, "delete", counting)

        records = [limits_model(name=f"row-{i}", value=i) for i in range(5)]
        for record in records:
            record.save()

        affected = limits_model.bulk_delete(records, keep_snapshot=True)

        assert affected == 5
        assert len(calls) == 3  # two rows per statement, then one
        assert all(record.deleted_snapshot is not None for record in records)
        assert [record.deleted_snapshot.fields["name"] for record in records] == [
            f"row-{i}" for i in range(5)
        ]

    def test_a_partial_batch_assigns_no_snapshot(self, limits_model, monkeypatch):
        _stub_limits(monkeypatch, limits_model, BatchLimitsSuggestion(max_parameters=2))

        records = [limits_model(name=f"row-{i}", value=i) for i in range(4)]
        for record in records:
            record.save()
        limits_model.find_one(records[0].id).delete()

        affected = limits_model.bulk_delete(records, keep_snapshot=True)

        assert affected == 3
        assert all(record.deleted_snapshot is None for record in records)
