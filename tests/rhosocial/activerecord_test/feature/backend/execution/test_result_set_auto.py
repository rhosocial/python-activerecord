# tests/rhosocial/activerecord_test/feature/backend/execution/test_result_set_auto.py
"""The execute() default decides result processing from the produced result set."""

import logging

import pytest

from rhosocial.activerecord.backend.base.execution import (
    AsyncExecutionMixin,
    ExecutionMixin,
)
from rhosocial.activerecord.backend.options import ExecutionOptions, StatementType
from rhosocial.activerecord.backend.result import QueryResult


class _Cursor:
    def __init__(self, description=None):
        self.description = description
        self.rowcount = 1 if description is not None else 0

    def execute(self, sql, params=None):
        return self

    def fetchall(self):
        return [(1,)] if self.description is not None else []

    def close(self):
        pass


class _Connection:
    closed = False

    def cursor(self):
        return _Cursor()


class _Base:
    def __init__(self, description):
        self._connection = None
        self.description = description
        self.logger = logging.getLogger("test.execute.result_set_auto")
        self.seen_is_select = None

    def connect(self):
        self._connection = _Connection()

    def _get_cursor(self):
        return _Cursor(self.description)

    def suggest_data_adapters(self):
        from rhosocial.activerecord.backend.suggestion.definitions import (
            DataAdapterSuggestion,
            SuggestionAnswerStatus,
            SuggestionValueState,
        )

        return DataAdapterSuggestion(SuggestionAnswerStatus.SATISFIED, SuggestionValueState.ABSENT, table={})

    def prepare_parameters(self, params, adapters):
        return params

    def _prepare_sql_and_params(self, sql, params):
        return sql, params

    def _execute_query(self, cursor, sql, params):
        return cursor

    def _process_result_set(self, cursor, is_select, adapters, mapping):
        self.seen_is_select = is_select
        return [{"id": 1}] if is_select else None

    def _build_query_result(self, cursor, data, duration):
        return QueryResult(affected_rows=cursor.rowcount, data=data, duration=duration)

    def _handle_auto_commit_if_needed(self):
        pass

    def _handle_execution_error(self, error):
        raise error


class _SyncBackend(ExecutionMixin, _Base):
    pass


class _AsyncBackend(AsyncExecutionMixin, _Base):
    async def connect(self):
        self._connection = _Connection()

    async def _get_cursor(self):
        return _Cursor(self.description)

    async def _execute_query(self, cursor, sql, params):
        return cursor

    async def _process_result_set(self, cursor, is_select, adapters, mapping):
        self.seen_is_select = is_select
        return [{"id": 1}] if is_select else None

    async def _handle_auto_commit_if_needed(self):
        pass

    async def _handle_execution_error(self, error):
        raise error


def _dml():
    return ExecutionOptions(stmt_type=StatementType.DML)


def test_dml_returning_is_processed_by_default():
    backend = _SyncBackend(description=[("id",)])
    result = backend.execute("UPDATE t SET x = 1 RETURNING id", options=_dml())
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


def test_dml_without_result_set_is_not_processed():
    backend = _SyncBackend(description=None)
    result = backend.execute("UPDATE t SET x = 1", options=_dml())
    assert backend.seen_is_select is False
    assert result.data is None


def test_explicit_false_wins_over_produced_result_set():
    backend = _SyncBackend(description=[("id",)])
    options = ExecutionOptions(
        stmt_type=StatementType.DML, process_result_set=False
    )
    result = backend.execute("UPDATE t SET x = 1 RETURNING id", options=options)
    assert backend.seen_is_select is False
    assert result.data is None


def test_dql_is_processed_without_description():
    backend = _SyncBackend(description=None)
    result = backend.execute(
        "SELECT id FROM t", options=ExecutionOptions(stmt_type=StatementType.DQL)
    )
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


def test_statement_without_options_processes_produced_result_set():
    """Bare execute() defaults to DDL, so the produced set must still count."""
    backend = _SyncBackend(description=[("id",)])
    result = backend.execute("UPDATE t SET x = 1 RETURNING id")
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


def test_non_dml_statement_with_result_set_is_processed():
    backend = _SyncBackend(description=[("id",)])
    result = backend.execute(
        "SHOW TABLES", options=ExecutionOptions(stmt_type=StatementType.DDL)
    )
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


def test_explicit_true_wins_without_result_set():
    backend = _SyncBackend(description=None)
    options = ExecutionOptions(
        stmt_type=StatementType.DML, process_result_set=True
    )
    result = backend.execute("UPDATE t SET x = 1", options=options)
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


def test_explicit_false_wins_over_dql():
    backend = _SyncBackend(description=[("id",)])
    options = ExecutionOptions(
        stmt_type=StatementType.DQL, process_result_set=False
    )
    result = backend.execute("SELECT id FROM t", options=options)
    assert backend.seen_is_select is False
    assert result.data is None


@pytest.mark.asyncio
async def test_async_dml_returning_is_processed_by_default():
    backend = _AsyncBackend(description=[("id",)])
    result = await backend.execute(
        "UPDATE t SET x = 1 RETURNING id", options=_dml()
    )
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


@pytest.mark.asyncio
async def test_async_statement_without_options_processes_produced_result_set():
    backend = _AsyncBackend(description=[("id",)])
    result = await backend.execute("UPDATE t SET x = 1 RETURNING id")
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


@pytest.mark.asyncio
async def test_async_dml_without_result_set_is_not_processed():
    backend = _AsyncBackend(description=None)
    result = await backend.execute("UPDATE t SET x = 1", options=_dml())
    assert backend.seen_is_select is False
    assert result.data is None


@pytest.mark.asyncio
async def test_async_dql_is_processed_without_description():
    backend = _AsyncBackend(description=None)
    result = await backend.execute(
        "SELECT id FROM t", options=ExecutionOptions(stmt_type=StatementType.DQL)
    )
    assert backend.seen_is_select is True
    assert result.data == [{"id": 1}]


@pytest.mark.asyncio
async def test_async_explicit_false_wins():
    backend = _AsyncBackend(description=[("id",)])
    options = ExecutionOptions(
        stmt_type=StatementType.DML, process_result_set=False
    )
    result = await backend.execute(
        "UPDATE t SET x = 1 RETURNING id", options=options
    )
    assert backend.seen_is_select is False
    assert result.data is None


@pytest.mark.asyncio
async def test_async_explicit_false_wins_over_dql():
    backend = _AsyncBackend(description=[("id",)])
    options = ExecutionOptions(
        stmt_type=StatementType.DQL, process_result_set=False
    )
    result = await backend.execute("SELECT id FROM t", options=options)
    assert backend.seen_is_select is False
    assert result.data is None

