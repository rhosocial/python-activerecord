# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_dml_returning_suggestion.py
"""The dummy dialect's insert-return suggestion.

The dummy dialect turns every switch on, so a table gets ``RETURNING``. The
lower branches are still reachable when ``supports_returning_insert`` is
withheld, which is how a caller tests the full decision without a server.
"""

from typing import Optional, Tuple

import pytest

from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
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
    "rhosocial.activerecord.backend.impl.dummy.suggestion.dml_returning_suggestion"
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
    assert suggestion.follow_up.consistency is consistency


@pytest.fixture
def dialect_without_returning(monkeypatch):
    for probe in (
        "supports_returning_insert",
        "supports_returning_update",
        "supports_returning_delete",
    ):
        monkeypatch.setattr(DummyDialect, probe, lambda self: False)
    return DummyDialect()


def test_the_dialect_implements_the_protocol():
    assert isinstance(DummyDialect(), DMLReturningSuggestionSupport)


def test_the_answer_comes_from_the_backend_suggestion_package():
    dialect = DummyDialect()
    assert dialect.suggest_dml_returning.__module__ == _IMPLEMENTATION_MODULE
    assert type(dialect).suggest_dml_returning.__module__ == _IMPLEMENTATION_MODULE


def test_a_view_is_not_writable():
    suggestion = DummyDialect().suggest_dml_returning(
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
def test_a_table_uses_returning_when_the_dialect_offers_it(bulk):
    suggestion = DummyDialect().suggest_dml_returning(
        _request(primary_key=_pk(integer=False, generated=False), bulk=bulk)
    )

    assert suggestion.writable
    assert suggestion.mechanism is ReturningMechanism.RETURNING
    assert suggestion.result is ReturningResult.ROW
    assert suggestion.columns is ReturningColumns.ANY
    assert suggestion.value_type is ReturningValueType.ANY
    assert suggestion.scope is (ReturningScope.PER_ROW if bulk else ReturningScope.SINGLE)
    assert suggestion.consistency is ReturningConsistency.NONE


@pytest.mark.parametrize("bulk", [False, True])
def test_a_generated_integer_key_uses_last_insert_id_without_returning(
    dialect_without_returning, bulk
):
    suggestion = dialect_without_returning.suggest_dml_returning(
        _request(primary_key=_pk(integer=True, generated=True), bulk=bulk)
    )

    _assert_last_insert_id(suggestion, bulk)


@pytest.mark.parametrize("bulk", [False, True])
def test_a_string_key_needs_a_follow_up_read_without_returning(dialect_without_returning, bulk):
    suggestion = dialect_without_returning.suggest_dml_returning(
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


def test_a_caller_key_needs_a_follow_up_read_without_returning(
    dialect_without_returning,
):
    suggestion = dialect_without_returning.suggest_dml_returning(
        _request(primary_key=_pk(integer=True, generated=False), caller_key=True)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )


def test_a_composite_key_needs_a_follow_up_read_without_returning(
    dialect_without_returning,
):
    suggestion = dialect_without_returning.suggest_dml_returning(
        _request(primary_key=_pk(columns=("tenant", "id")), caller_key=True)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
    )


def test_a_keyless_table_is_writable_without_a_return(dialect_without_returning):
    suggestion = dialect_without_returning.suggest_dml_returning(_request(primary_key=None))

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
def test_returning_answers_every_operation(operation):
    suggestion = DummyDialect().suggest_dml_returning(
        _request(primary_key=_pk(), operation=operation)
    )

    assert suggestion.mechanism is ReturningMechanism.RETURNING
    assert suggestion.result is ReturningResult.ROW
    assert suggestion.scope is ReturningScope.SINGLE


def test_update_reads_after_the_write_without_returning(dialect_without_returning):
    suggestion = dialect_without_returning.suggest_dml_returning(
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


def test_delete_reads_before_the_write_without_returning(dialect_without_returning):
    suggestion = dialect_without_returning.suggest_dml_returning(
        _request(primary_key=None, operation=DMLOperation.DELETE)
    )

    _assert_follow_up(
        suggestion,
        timing=FollowUpTiming.BEFORE_WRITE,
        key_source=FollowUpKeySource.WRITE_PREDICATE,
    )
