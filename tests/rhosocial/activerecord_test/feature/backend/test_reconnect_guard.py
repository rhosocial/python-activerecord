# tests/rhosocial/activerecord_test/feature/backend/test_reconnect_guard.py
"""The reconnect guard refuses to replace a connection inside a transaction."""

from types import SimpleNamespace

import pytest

from rhosocial.activerecord.backend.base import ensure_reconnect_allowed, retry_allowed
from rhosocial.activerecord.backend.base.hooks import ExecutionHooksMixin
from rhosocial.activerecord.backend.errors import ConnectionLostError, TransactionError
from rhosocial.activerecord.backend.transaction import TransactionManager, TransactionState


def test_reconnect_is_allowed_without_a_transaction():
    ensure_reconnect_allowed(SimpleNamespace(in_transaction=False))


def test_a_backend_without_the_property_is_treated_as_idle():
    ensure_reconnect_allowed(SimpleNamespace())


def test_reconnect_is_refused_inside_a_transaction():
    backend = SimpleNamespace(in_transaction=True)
    with pytest.raises(ConnectionLostError, match="active transaction"):
        ensure_reconnect_allowed(backend, action="ping")


def test_the_refusal_names_the_action_and_the_recovery():
    backend = SimpleNamespace(in_transaction=True)
    with pytest.raises(ConnectionLostError) as caught:
        ensure_reconnect_allowed(backend, action="exchange partition")
    message = str(caught.value)
    assert "exchange partition" in message
    assert "roll back or abort" in message

class _HookBackend(ExecutionHooksMixin):
    """The smallest object the auto-commit hook needs."""

    def __init__(self, failed):
        self._transaction_manager = SimpleNamespace(is_failed=failed)
        self.committed = 0

    @property
    def in_transaction(self):
        return True

    def _handle_auto_commit(self):
        self.committed += 1


def test_a_failed_transaction_blocks_auto_commit():
    backend = _HookBackend(failed=True)
    with pytest.raises(TransactionError, match="transaction failed"):
        backend._handle_auto_commit_if_needed()
    assert backend.committed == 0


def test_a_healthy_transaction_still_skips_auto_commit():
    backend = _HookBackend(failed=False)
    backend._handle_auto_commit_if_needed()
    assert backend.committed == 0


def test_is_failed_reads_both_the_flag_and_the_state():
    manager = object.__new__(TransactionManager)
    manager._failed = False
    manager._state = TransactionState.FAILED
    assert manager.is_failed
    manager._state = TransactionState.INACTIVE
    assert not manager.is_failed
    manager._failed = True
    assert manager.is_failed

def test_retry_is_off_by_default():
    assert retry_allowed(SimpleNamespace()) is False
    assert retry_allowed(SimpleNamespace(config=SimpleNamespace())) is False
    assert retry_allowed(SimpleNamespace(config=SimpleNamespace(options={}))) is False


def test_retry_requires_an_explicit_opt_in():
    opted_in = SimpleNamespace(config=SimpleNamespace(options={"retry_on_transient": True}))
    opted_out = SimpleNamespace(config=SimpleNamespace(options={"retry_on_transient": False}))
    assert retry_allowed(opted_in) is True
    assert retry_allowed(opted_out) is False