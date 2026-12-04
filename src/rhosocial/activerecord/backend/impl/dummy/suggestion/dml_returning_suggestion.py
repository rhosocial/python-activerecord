# src/rhosocial/activerecord/backend/impl/dummy/suggestion/dml_returning_suggestion.py
"""Dummy backend's DML-return suggestion.

The dummy dialect answers capabilities as the shared SQL vocabulary, and its
``supports_returning_*`` probes are True, so a table gets ``RETURNING`` for
INSERT, UPDATE and DELETE. The paths below ``RETURNING`` mirror SQLite, which
the dummy backend stands in for when a test drives the suggestion layer without
a real server.
"""

from typing import Optional

from ....suggestion import (
    BatchKeyLayout,
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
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
    follow_up_read,
)

_NOT_WRITABLE = DMLReturningSuggestion(
    writable=False,
    mechanism=ReturningMechanism.NONE,
    result=ReturningResult.NONE,
    columns=ReturningColumns.NONE,
    value_type=ReturningValueType.NONE,
    scope=ReturningScope.NONE,
    consistency=ReturningConsistency.NONE,
)

_NO_RETURN = DMLReturningSuggestion(
    writable=True,
    mechanism=ReturningMechanism.NONE,
    result=ReturningResult.NONE,
    columns=ReturningColumns.NONE,
    value_type=ReturningValueType.NONE,
    scope=ReturningScope.NONE,
    consistency=ReturningConsistency.NONE,
)


def _has_single_generated_integer_key(primary_key: Optional[PrimaryKeyShape]) -> bool:
    """Whether ``last_insert_id`` can stand for the new row's key."""
    if primary_key is None:
        return False
    return len(primary_key.columns) == 1 and primary_key.integer and primary_key.database_generated


def _returning_plan(bulk: bool) -> DMLReturningSuggestion:
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.RETURNING,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.PER_ROW if bulk else ReturningScope.SINGLE,
        consistency=ReturningConsistency.NONE,
    )


def _last_insert_id_plan(bulk: bool) -> DMLReturningSuggestion:
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.LAST_INSERT_ID,
        result=ReturningResult.SCALAR,
        columns=ReturningColumns.PRIMARY_KEY_ONLY,
        value_type=ReturningValueType.INTEGER,
        scope=ReturningScope.FIRST_OF_BATCH if bulk else ReturningScope.SINGLE,
        consistency=ReturningConsistency.NONE,
        # The dummy backend stands in for SQLite; its fake id represents the
        # whole batch as consecutive values.
        batch_keys=BatchKeyLayout.FROM_FIRST if bulk else BatchKeyLayout.NONE,
    )


def _follow_up_plan(
    key_source: FollowUpKeySource, *, timing: FollowUpTiming
) -> DMLReturningSuggestion:
    consistency = (
        ReturningConsistency.SAME_TRANSACTION
        if timing is FollowUpTiming.BEFORE_WRITE
        else ReturningConsistency.SAME_SESSION
    )
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=consistency,
        follow_up=follow_up_read(key_source, timing=timing, consistency=consistency),
    )


class DummyDMLReturningSuggestionMixin:
    """Suggest the dummy dialect's DML-return plan."""

    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return _NOT_WRITABLE

        if request.operation is DMLOperation.INSERT:
            if self.supports_returning_insert():
                return _returning_plan(request.bulk)
            if _has_single_generated_integer_key(request.primary_key):
                return _last_insert_id_plan(request.bulk)
            if request.caller_key:
                return _follow_up_plan(
                    FollowUpKeySource.PRIMARY_KEY, timing=FollowUpTiming.AFTER_WRITE
                )
            if request.natural_key:
                return _follow_up_plan(
                    FollowUpKeySource.NATURAL_KEY, timing=FollowUpTiming.AFTER_WRITE
                )
            return _NO_RETURN

        if request.operation is DMLOperation.UPDATE:
            if self.supports_returning_update():
                return _returning_plan(request.bulk)
            key_source = (
                FollowUpKeySource.PRIMARY_KEY
                if request.caller_key
                else FollowUpKeySource.WRITE_PREDICATE
            )
            return _follow_up_plan(key_source, timing=FollowUpTiming.AFTER_WRITE)

        if self.supports_returning_delete():
            return _returning_plan(request.bulk)
        key_source = (
            FollowUpKeySource.PRIMARY_KEY
            if request.caller_key
            else FollowUpKeySource.WRITE_PREDICATE
        )
        return _follow_up_plan(key_source, timing=FollowUpTiming.BEFORE_WRITE)
