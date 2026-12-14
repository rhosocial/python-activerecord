# tests/rhosocial/activerecord_test/feature/backend/core/test_isolation_level_gate.py
"""A dialect answers which isolation levels it can request; the manager applies it.

No engine silently downgrades a requested level: an unsupported one raises
``UnsupportedIsolationLevelError`` before the transaction starts.
"""

import pytest

from rhosocial.activerecord.backend.errors import UnsupportedIsolationLevelError
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.suggestion import IsolationVerdict
from rhosocial.activerecord.backend.transaction import IsolationLevel


@pytest.fixture
def sqlite_backend(tmp_path):
    backend = SQLiteBackend(
        connection_config=SQLiteConnectionConfig(database=str(tmp_path / "isolation.db"))
    )
    backend.connect()
    yield backend
    backend.disconnect()


class TestSQLiteLevels:
    def test_sqlite_switches_match_its_manager(self, sqlite_backend):
        dialect = sqlite_backend.dialect
        assert dialect.supports_isolation_level_read_uncommitted() is True
        assert dialect.supports_isolation_level_read_committed() is False
        assert dialect.supports_isolation_level_repeatable_read() is False
        assert dialect.supports_isolation_level_serializable() is True
        assert dialect.supports_isolation_level_snapshot() is False

    def test_the_suggestion_is_derived_from_the_switches(self, sqlite_backend):
        dialect = sqlite_backend.dialect
        suggestion = dialect.suggest_isolation_levels()
        assert suggestion.levels == (
            IsolationLevel.READ_UNCOMMITTED,
            IsolationLevel.SERIALIZABLE,
        )
        assert suggestion.verdict(IsolationLevel.SERIALIZABLE) is IsolationVerdict.LISTED
        assert suggestion.verdict(IsolationLevel.READ_COMMITTED) is IsolationVerdict.UNLISTED

    def test_setting_an_unsupported_level_is_refused(self, sqlite_backend):
        manager = sqlite_backend.transaction_manager
        original = manager.isolation_level
        with pytest.raises(UnsupportedIsolationLevelError, match="READ_COMMITTED"):
            manager.isolation_level = IsolationLevel.READ_COMMITTED
        assert manager.isolation_level is original

    def test_a_supported_level_is_accepted(self, sqlite_backend):
        manager = sqlite_backend.transaction_manager
        manager.isolation_level = IsolationLevel.SERIALIZABLE
        assert manager.isolation_level is IsolationLevel.SERIALIZABLE

    def test_the_transaction_context_refuses_before_beginning(self, sqlite_backend):
        manager = sqlite_backend.transaction_manager
        original = manager.isolation_level
        with pytest.raises(UnsupportedIsolationLevelError, match="SNAPSHOT"):
            with manager.transaction(isolation_level=IsolationLevel.SNAPSHOT):
                pass
        assert manager.isolation_level is original
        assert manager.is_active is False


class TestDummyLevels:
    def test_dummy_answers_every_switch(self):
        dialect = DummyDialect()
        assert dialect.supports_isolation_level_read_uncommitted() is True
        assert dialect.supports_isolation_level_read_committed() is True
        assert dialect.supports_isolation_level_repeatable_read() is True
        assert dialect.supports_isolation_level_serializable() is True
        assert dialect.supports_isolation_level_snapshot() is True
        for level in IsolationLevel:
            assert level in dialect.suggest_isolation_levels().levels, level
