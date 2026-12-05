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
    BatchKeyLayout,
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpLock,
    FollowUpReadPlan,
    FollowUpTiming,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    follow_up_read,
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
            scope=ReturningScope.NONE,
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
        ReturningMechanism.IMMEDIATE,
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
    assert ReturningColumns.KEY_ONLY.value == "key_only"
    assert ReturningScope.BATCH_SCALAR.value == "batch_scalar"
    assert set(BatchKeyLayout) == {
        BatchKeyLayout.FROM_FIRST,
        BatchKeyLayout.FROM_LAST,
        BatchKeyLayout.NONE,
    }


def test_the_request_defaults_to_an_insert():
    request = DMLReturningRequest(object_kind=ObjectKind.TABLE, primary_key=None)

    assert request.operation is DMLOperation.INSERT


def test_immediacy_is_a_property_of_the_mechanism():
    assert ReturningMechanism.IMMEDIATE.is_immediate is True
    assert ReturningMechanism.FOLLOW_UP.is_immediate is False
    assert ReturningMechanism.NONE.is_immediate is False


def test_a_follow_up_answer_requires_an_executable_recipe():
    plan = follow_up_read(FollowUpKeySource.NATURAL_KEY)
    suggestion = DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        scope=ReturningScope.SINGLE,
        follow_up=plan,
    )

    assert suggestion.follow_up is plan
    with pytest.raises(ValueError):
        DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.FOLLOW_UP,
            result=ReturningResult.ROW,
            columns=ReturningColumns.ANY,
            scope=ReturningScope.SINGLE,
        )
    with pytest.raises(ValueError):
        DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            scope=ReturningScope.NONE,
            follow_up=plan,
        )


def test_a_follow_up_plan_carries_timing_key_and_lock_only():
    plan = follow_up_read(
        FollowUpKeySource.WRITE_PREDICATE,
        timing=FollowUpTiming.BEFORE_WRITE,
        lock=FollowUpLock.ROW,
    )

    assert isinstance(plan, FollowUpReadPlan)
    assert plan.timing is FollowUpTiming.BEFORE_WRITE
    assert plan.key_source is FollowUpKeySource.WRITE_PREDICATE
    assert plan.lock is FollowUpLock.ROW


def test_a_dialect_implementing_the_method_satisfies_the_protocol():
    assert isinstance(_ProbeDialect(), DMLReturningSuggestionSupport)


def test_the_key_shape_carries_the_scalar_identity_conditions():
    key = PrimaryKeyShape(columns=("id",), integer=True, database_generated=True)

    assert key.columns == ("id",)
    assert key.integer is True
    assert key.database_generated is True
