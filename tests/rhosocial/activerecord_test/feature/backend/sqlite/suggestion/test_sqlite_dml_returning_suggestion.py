# tests/rhosocial/activerecord_test/feature/backend/sqlite/suggestion/test_dml_returning_suggestion.py
"""SQLite's insert-return suggestion, before and after the 3.35 boundary."""

from typing import Optional, Tuple

import pytest

from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
    DMLReturningSuggestionSupport,
    FollowUpKeySource,
    FollowUpTiming,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    ReturningConsistency,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
)

_IMPLEMENTATION_MODULE = (
    "rhosocial.activerecord.backend.impl.sqlite.suggestion.dml_returning_suggestion"
)


def _pk(
    columns: Tuple[str, ...] = ("id",),
    integer: bool = True,
    generated: bool = True,
) -> PrimaryKeyShape:
    return PrimaryKeyShape(columns=columns, integer=integer, database_generated=generated)


def _request(
    object_kind: ObjectKind = ObjectKind.TABLE,
    primary_key: Optional[PrimaryKeyShape] = None,
    natural_key: bool = False,
    caller_key: bool = False,
    bulk: bool = False,
    operation: DMLOperation = DMLOperation.INSERT,
) -> DMLReturningRequest:
    return DMLReturningRequest(
        object_kind=object_kind,
        primary_key=primary_key,
        natural_key=natural_key,
        caller_key=caller_key,
        bulk=bulk,
        operation=operation,
    )


def _assert_last_insert_id(suggestion: DMLReturningSuggestion, bulk: bool) -> None:
    assert suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.LAST_INSERT_ID
    assert suggestion.result is ReturningResult.SCALAR
    assert suggestion.columns is ReturningColumns.PRIMARY_KEY_ONLY
    assert suggestion.value_type is ReturningValueType.INTEGER
    assert suggestion.scope is (ReturningScope.FIRST_OF_BATCH if bulk else ReturningScope.SINGLE)
    assert suggestion.consistency is ReturningConsistency.NONE


def _assert_follow_up(
    suggestion: DMLReturningSuggestion,
    *,
    timing: FollowUpTiming,
    key_source: FollowUpKeySource,
) -> None:
    consistency = (
        ReturningConsistency.SAME_TRANSACTION
        if timing is FollowUpTiming.BEFORE_WRITE
        else ReturningConsistency.SAME_TRANSACTION
    )
    assert suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.FOLLOW_UP
    assert suggestion.result is ReturningResult.ROW
    assert suggestion.columns is ReturningColumns.ANY
    assert suggestion.value_type is ReturningValueType.ANY
    assert suggestion.scope is ReturningScope.SINGLE
    assert suggestion.consistency is consistency
    assert suggestion.follow_up is not None
    assert suggestion.follow_up.timing is timing
    assert suggestion.follow_up.key_source is key_source
    assert suggestion.follow_up.columns is ReturningColumns.ANY
    assert suggestion.follow_up.scope is ReturningScope.SINGLE
    assert suggestion.follow_up.consistency is consistency


def test_the_dialect_implements_the_protocol():
    assert isinstance(SQLiteDialect(version=(3, 35, 0)), DMLReturningSuggestionSupport)


def test_the_answer_comes_from_the_backend_suggestion_package():
    dialect = SQLiteDialect(version=(3, 35, 0))
    assert dialect.suggest_dml_returning.__module__ == _IMPLEMENTATION_MODULE
    assert type(dialect).suggest_dml_returning.__module__ == _IMPLEMENTATION_MODULE


@pytest.mark.parametrize("version", [(3, 34, 0), (3, 35, 0)])
def test_a_view_is_not_writable_in_any_version(version):
    suggestion = SQLiteDialect(version=version).suggest_dml_returning(
        _request(object_kind=ObjectKind.VIEW, primary_key=_pk())
    )

    assert not suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.NONE
    assert suggestion.result is ReturningResult.NONE
    assert suggestion.columns is ReturningColumns.NONE
    assert suggestion.value_type is ReturningValueType.NONE
    assert suggestion.scope is ReturningScope.NONE
    assert suggestion.consistency is ReturningConsistency.NONE


@pytest.mark.parametrize("bulk", [False, True])
def test_a_table_uses_returning_at_or_after_3_35(bulk):
    dialect = SQLiteDialect(version=(3, 35, 0))
    suggestion = dialect.suggest_dml_returning(_request(primary_key=_pk(), bulk=bulk))

    assert suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.RETURNING
    assert suggestion.result is ReturningResult.ROW
    assert suggestion.columns is ReturningColumns.ANY
    assert suggestion.value_type is ReturningValueType.ANY
    assert suggestion.scope is (ReturningScope.PER_ROW if bulk else ReturningScope.SINGLE)
    assert suggestion.consistency is ReturningConsistency.NONE


@pytest.mark.parametrize("bulk", [False, True])
def test_before_3_35_a_generated_integer_key_uses_last_insert_id(bulk):
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=_pk(integer=True, generated=True), bulk=bulk)
    )

    _assert_last_insert_id(suggestion, bulk)


@pytest.mark.parametrize("bulk", [False, True])
def test_before_3_35_a_string_key_needs_a_follow_up_read(bulk):
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(
            primary_key=_pk(integer=False, generated=False),
            natural_key=True,
            bulk=bulk,
        )
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.NATURAL_KEY,
    )
    # A follow-up read is keyed, so it stays a single-row plan even in a batch.
    assert suggestion.scope is ReturningScope.SINGLE


def test_before_3_35_a_caller_key_falls_through_to_follow_up():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=_pk(integer=True, generated=False), caller_key=True)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )


def test_before_3_35_a_composite_key_needs_a_follow_up_read():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=_pk(columns=("tenant", "id")), caller_key=True)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )


def test_before_3_35_a_keyless_table_is_writable_without_a_return():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(_request(primary_key=None))

    assert suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.NONE
    assert suggestion.result is ReturningResult.NONE
    assert suggestion.columns is ReturningColumns.NONE
    assert suggestion.value_type is ReturningValueType.NONE
    assert suggestion.scope is ReturningScope.NONE
    assert suggestion.consistency is ReturningConsistency.NONE


@pytest.mark.parametrize(
    "operation",
    [DMLOperation.INSERT, DMLOperation.UPDATE, DMLOperation.DELETE],
    ids=["insert", "update", "delete"],
)
def test_3_35_uses_returning_for_every_operation(operation):
    dialect = SQLiteDialect(version=(3, 35, 0))
    suggestion = dialect.suggest_dml_returning(_request(primary_key=_pk(), operation=operation))

    assert suggestion.mechanism is ReturningMechanism.RETURNING
    assert suggestion.result is ReturningResult.ROW
    assert suggestion.scope is ReturningScope.SINGLE


def test_before_3_35_update_reads_after_the_write():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(
            primary_key=_pk(integer=False, generated=False),
            caller_key=True,
            operation=DMLOperation.UPDATE,
        )
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )


def test_before_3_35_update_without_a_key_uses_the_write_predicate():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=None, operation=DMLOperation.UPDATE)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.WRITE_PREDICATE,
    )


def test_before_3_35_delete_reads_before_the_write():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=_pk(), caller_key=True, operation=DMLOperation.DELETE)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.BEFORE_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )
    assert suggestion.consistency is ReturningConsistency.SAME_TRANSACTION


def test_delete_never_reads_after_the_write():
    dialect = SQLiteDialect(version=(3, 34, 0))
    suggestion = dialect.suggest_dml_returning(
        _request(primary_key=None, operation=DMLOperation.DELETE)
    )

    assert suggestion.follow_up is not None
    assert suggestion.follow_up.timing is FollowUpTiming.BEFORE_WRITE
    assert suggestion.follow_up.key_source is FollowUpKeySource.WRITE_PREDICATE
