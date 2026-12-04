# tests/rhosocial/activerecord_test/feature/backend/core/test_dml_returning_suggestion_api.py
"""The shared insert-return request/answer, exercised without a database.

The contract itself is a cross-backend one; this file only fixes the shape at
the core side: the enums are the controlled vocabulary, the request and answer
are frozen values, and a dialect that implements the protocol is accepted by
``isinstance``.
"""

from __future__ import annotations

import dataclasses

import pytest

from rhosocial.activerecord.backend.suggestion.definitions import (
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpReadPlan,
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
from rhosocial.activerecord.backend.suggestion.protocols import (
    DMLReturningSuggestionSupport,
)

pytestmark = [pytest.mark.feature]


class _ProbeDialect:
    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        return DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            value_type=ReturningValueType.NONE,
            scope=ReturningScope.NONE,
            consistency=ReturningConsistency.NONE,
        )


def test_the_request_and_answer_are_frozen():
    request = DMLReturningRequest(object_kind=ObjectKind.TABLE, primary_key=None)
    answer = _ProbeDialect().suggest_dml_returning(request)

    assert dataclasses.is_dataclass(request)
    assert dataclasses.is_dataclass(answer)
    with pytest.raises(dataclasses.FrozenInstanceError):
        request.bulk = True
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.writable = False


def test_the_controlled_vocabulary_is_complete():
    assert set(ObjectKind) == {ObjectKind.TABLE, ObjectKind.VIEW}
    assert set(DMLOperation) == {
        DMLOperation.INSERT,
        DMLOperation.UPDATE,
        DMLOperation.DELETE,
    }
    assert set(ReturningMechanism) == {
        ReturningMechanism.RETURNING,
        ReturningMechanism.OUTPUT,
        ReturningMechanism.RETURNING_INTO,
        ReturningMechanism.LAST_INSERT_ID,
        ReturningMechanism.FOLLOW_UP,
        ReturningMechanism.NONE,
    }
    assert set(ReturningResult) == {
        ReturningResult.ROW,
        ReturningResult.SCALAR,
        ReturningResult.NONE,
    }
    assert set(FollowUpTiming) == {
        FollowUpTiming.AFTER_WRITE,
        FollowUpTiming.BEFORE_WRITE,
    }
    assert set(FollowUpKeySource) == {
        FollowUpKeySource.PRIMARY_KEY,
        FollowUpKeySource.NATURAL_KEY,
        FollowUpKeySource.WRITE_PREDICATE,
    }
    assert ReturningColumns.PRIMARY_KEY_ONLY.value == "primary_key_only"
    assert ReturningValueType.INTEGER.value == "integer"
    assert ReturningScope.FIRST_OF_BATCH.value == "first_of_batch"
    assert ReturningConsistency.SAME_TRANSACTION.value == "same_transaction"


def test_the_request_defaults_to_an_insert():
    request = DMLReturningRequest(object_kind=ObjectKind.TABLE, primary_key=None)

    assert request.operation is DMLOperation.INSERT


def test_immediacy_is_a_property_of_the_mechanism():
    assert ReturningMechanism.RETURNING.is_immediate is True
    assert ReturningMechanism.OUTPUT.is_immediate is True
    assert ReturningMechanism.RETURNING_INTO.is_immediate is True
    assert ReturningMechanism.LAST_INSERT_ID.is_immediate is False
    assert ReturningMechanism.FOLLOW_UP.is_immediate is False
    assert ReturningMechanism.NONE.is_immediate is False


def test_a_follow_up_answer_cannot_be_best_effort():
    plan = FollowUpReadPlan(
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        columns=ReturningColumns.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )
    with pytest.raises(ValueError, match="SAME_TRANSACTION"):
        DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.FOLLOW_UP,
            result=ReturningResult.ROW,
            columns=ReturningColumns.ANY,
            value_type=ReturningValueType.ANY,
            scope=ReturningScope.SINGLE,
            consistency=ReturningConsistency.NONE,
            follow_up=plan,
        )


def test_follow_up_requires_an_executable_recipe():
    plan = FollowUpReadPlan(
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.NATURAL_KEY,
        columns=ReturningColumns.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )
    suggestion = DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        follow_up=plan,
    )

    assert suggestion.follow_up is plan
    with pytest.raises(ValueError):
        DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.FOLLOW_UP,
            result=ReturningResult.ROW,
            columns=ReturningColumns.ANY,
            value_type=ReturningValueType.ANY,
            scope=ReturningScope.SINGLE,
            consistency=ReturningConsistency.SAME_TRANSACTION,
        )
    with pytest.raises(ValueError):
        DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            value_type=ReturningValueType.NONE,
            scope=ReturningScope.NONE,
            consistency=ReturningConsistency.NONE,
            follow_up=plan,
        )


def test_a_dialect_implementing_the_method_satisfies_the_protocol():
    assert isinstance(_ProbeDialect(), DMLReturningSuggestionSupport)


def test_the_key_shape_carries_the_last_insert_id_conditions():
    key = PrimaryKeyShape(columns=("id",), integer=True, database_generated=True)

    assert key.columns == ("id",)
    assert key.integer is True
    assert key.database_generated is True
