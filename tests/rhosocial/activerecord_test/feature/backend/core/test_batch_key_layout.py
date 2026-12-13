# tests/rhosocial/activerecord_test/feature/backend/core/test_batch_key_layout.py
"""A batch's reported key is only usable when the dialect says how to read it."""

import pytest

from rhosocial.activerecord.backend.suggestion import (
    BatchKeyLayout,
    DMLReturningSuggestion,
    ReturningColumns,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
)
from rhosocial.activerecord.base.bulk_operations import _first_generated_key


class _Record:
    def __init__(self, value=None):
        self.id = value


def _plan(layout, scope=ReturningScope.BATCH_SCALAR, step=1):
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.IMMEDIATE,
        result=ReturningResult.SCALAR,
        columns=ReturningColumns.KEY_ONLY,
        scope=scope,
        batch_keys=layout,
        batch_key_step=step,
    )


def test_from_first_reads_the_reported_value_as_the_first_key():
    plan = _plan(BatchKeyLayout.FROM_FIRST)
    assert _first_generated_key(plan, 10, 3, [_Record(), _Record(), _Record()], "id") == 10


def test_from_last_subtracts_the_rest_of_the_batch():
    plan = _plan(BatchKeyLayout.FROM_LAST)
    assert _first_generated_key(plan, 12, 3, [_Record(), _Record(), _Record()], "id") == 10


def test_a_step_greater_than_one_is_honoured():
    plan = _plan(BatchKeyLayout.FROM_FIRST, step=2)
    assert _first_generated_key(plan, 10, 3, [_Record(), _Record(), _Record()], "id") == 10
    assert plan.batch_key_step == 2

    plan = _plan(BatchKeyLayout.FROM_LAST, step=2)
    assert _first_generated_key(plan, 14, 3, [_Record(), _Record(), _Record()], "id") == 10


def test_none_never_invents_a_key():
    plan = _plan(BatchKeyLayout.NONE)
    assert _first_generated_key(plan, 10, 3, [_Record(), _Record(), _Record()], "id") is None


def test_a_caller_supplied_key_breaks_the_consecutive_assumption():
    plan = _plan(BatchKeyLayout.FROM_FIRST)
    records = [_Record(5), _Record(), _Record()]
    assert _first_generated_key(plan, 10, 3, records, "id") is None


def test_a_missing_reported_value_is_not_a_key():
    plan = _plan(BatchKeyLayout.FROM_FIRST)
    assert _first_generated_key(plan, None, 3, [_Record()] * 3, "id") is None


def test_batch_keys_are_only_legal_on_a_batch_scalar_scope():
    with pytest.raises(ValueError, match="BATCH_SCALAR"):
        _plan(BatchKeyLayout.FROM_FIRST, scope=ReturningScope.SINGLE)
