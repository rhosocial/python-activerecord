# tests/rhosocial/activerecord_test/feature/basic/field_generation/test_timestamp_event_clock.py
"""Targeted regression tests for the event-owned timestamp clock.

One write event computes one ``now``. Every timestamp field stamped by that
event reads the same value, so INSERT cannot produce a created/updated gap and
soft delete / restore share the clock with ``updated_at``.
"""

from datetime import datetime, timezone
from typing import Optional

import rhosocial.activerecord.interface.model as model_interface
from rhosocial.activerecord.field import DefaultSoftDeleteMixin, DefaultTimestampMixin
from rhosocial.activerecord.interface.base import ModelEvent
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.types import WriteOperation

FIXED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)


class StampModel(DefaultTimestampMixin, DefaultSoftDeleteMixin, ActiveRecord):
    __primary_key__ = "id"
    id: Optional[int] = None


def _fake_clock(monkeypatch, calls):
    class Clock:
        @staticmethod
        def now(tz):
            calls.append(tz)
            return FIXED

    monkeypatch.setattr(model_interface, "datetime", Clock)


def test_insert_event_reads_clock_once_and_stamps_both_fields(monkeypatch):
    calls = []
    _fake_clock(monkeypatch, calls)

    instance = StampModel()
    data: dict = {}
    instance._trigger_event(ModelEvent.BEFORE_INSERT, data=data)

    assert len(calls) == 1
    assert data["created_at"] == data["updated_at"] == FIXED
    assert instance.created_at == instance.updated_at == FIXED


def test_update_event_only_moves_updated_at(monkeypatch):
    calls = []
    _fake_clock(monkeypatch, calls)

    instance = StampModel(created_at=FIXED, updated_at=FIXED)
    data: dict = {"id": 1}
    instance._trigger_event(ModelEvent.BEFORE_UPDATE, data=data, operation=WriteOperation.UPDATE)

    assert len(calls) == 1
    assert "created_at" not in data
    assert data["updated_at"] == FIXED
    assert instance.created_at == FIXED


def test_soft_delete_and_restore_are_update_sub_operations(monkeypatch):
    calls = []
    _fake_clock(monkeypatch, calls)

    instance = StampModel()
    delete_data: dict = {}
    instance._trigger_event(
        ModelEvent.BEFORE_UPDATE, data=delete_data, operation=WriteOperation.SOFT_DELETE
    )
    assert delete_data["updated_at"] == delete_data["deleted_at"] == FIXED

    restore_data: dict = {}
    instance._trigger_event(
        ModelEvent.BEFORE_UPDATE, data=restore_data, operation=WriteOperation.RESTORE
    )
    assert restore_data["updated_at"] == FIXED
    assert restore_data["deleted_at"] is None

    # Soft delete / restore use BEFORE_UPDATE; no top-level events were added.
    assert {e.name for e in ModelEvent} == {
        "BEFORE_VALIDATE",
        "AFTER_VALIDATE",
        "BEFORE_INSERT",
        "AFTER_INSERT",
        "BEFORE_UPDATE",
        "AFTER_UPDATE",
        "BEFORE_DELETE",
        "AFTER_DELETE",
    }
