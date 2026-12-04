# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/dml_returning_suggestion.py
"""SQLite's DML-return suggestion.

SQLite gained the ``RETURNING`` clause in 3.35.0. Before that a single-column,
database-generated integer primary key still lets the caller read ``lastrowid``,
which is the value the sqlite3 driver exposes as ``last_insert_id``. Anything
else needs a follow-up read keyed by a natural or caller-supplied key.

A follow-up read is operation-aware: INSERT and UPDATE read after the write, by
the key or the write predicate; DELETE must read before the write, because the
row no longer exists afterwards.

The version gate is the dialect's own ``supports_returning_*``; the request
never carries a version.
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
        # sqlite3 reports lastrowid after the statement, which is the last
        # inserted row of a multi-row INSERT, not the first.
        batch_keys=BatchKeyLayout.FROM_LAST if bulk else BatchKeyLayout.NONE,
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


def _insert_follow_up_key(request: DMLReturningRequest) -> Optional[FollowUpKeySource]:
    if request.caller_key:
        return FollowUpKeySource.PRIMARY_KEY
    if request.natural_key:
        return FollowUpKeySource.NATURAL_KEY
    return None


class SQLiteDMLReturningSuggestionMixin:
    """Suggest SQLite's DML-return plan for the configured version."""

    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return _NOT_WRITABLE

        if request.operation is DMLOperation.INSERT:
            if self.supports_returning_insert():
                return _returning_plan(request.bulk)
            if _has_single_generated_integer_key(request.primary_key):
                return _last_insert_id_plan(request.bulk)
            key_source = _insert_follow_up_key(request)
            if key_source is not None:
                return _follow_up_plan(key_source, timing=FollowUpTiming.AFTER_WRITE)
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
