# tests/rhosocial/activerecord_test/feature/basic/upsert/test_upsert_outcome.py
"""The typed result of a policy-driven save.

``UpsertOutcome`` is an ``int`` subclass: the affected row count keeps its
numeric meaning, and the status rides along. The rules here are the value's
own; no database is involved.
"""

from __future__ import annotations

import pytest

from rhosocial.activerecord.base import UpsertOutcome, UpsertStatus
from rhosocial.activerecord.backend.suggestion import ConflictAction


@pytest.mark.parametrize(
    ("action", "affected_rows", "expected"),
    (
        (ConflictAction.DO_NOTHING, 0, UpsertStatus.IGNORED),
        (ConflictAction.DO_NOTHING, 1, UpsertStatus.INSERTED),
        (ConflictAction.DO_UPDATE, 0, UpsertStatus.UNCHANGED),
        (ConflictAction.DO_UPDATE, 2, UpsertStatus.WRITTEN),
    ),
)
def test_the_action_and_the_count_decide_the_status(action, affected_rows, expected):
    outcome = UpsertOutcome.for_policy(action, affected_rows, record_is_new=True)

    assert outcome.status is expected
    assert outcome.affected_rows == affected_rows
    assert outcome.action is action


def test_it_is_still_an_int_for_existing_callers():
    outcome = UpsertOutcome.for_policy(
        ConflictAction.DO_NOTHING, 0, record_is_new=True
    )

    assert outcome == 0
    assert int(outcome) == 0
    assert outcome + 1 == 1
    assert sum([outcome, 2]) == 2
    assert not outcome


def test_the_instance_state_is_part_of_the_outcome():
    written = UpsertOutcome.for_policy(
        ConflictAction.DO_UPDATE, 1, record_is_new=False
    )
    ignored = UpsertOutcome.for_policy(
        ConflictAction.DO_NOTHING, 0, record_is_new=True
    )

    assert written.record_is_new is False
    assert ignored.record_is_new is True


def test_the_outcome_is_a_value_not_mutable_state():
    outcome = UpsertOutcome.for_policy(
        ConflictAction.DO_NOTHING, 1, record_is_new=False
    )

    with pytest.raises(AttributeError):
        outcome.status = UpsertStatus.IGNORED


def test_a_negative_count_or_a_non_enum_action_is_rejected():
    with pytest.raises(ValueError):
        UpsertOutcome.for_policy(ConflictAction.DO_NOTHING, -1, record_is_new=True)
    with pytest.raises(TypeError):
        UpsertOutcome.for_policy("do_nothing", 0, record_is_new=True)
