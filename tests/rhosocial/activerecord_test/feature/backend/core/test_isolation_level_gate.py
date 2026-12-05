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
    def test_sqlite_claims_the_levels_its_manager_implements(self, sqlite_backend):
        dialect = sqlite_backend.dialect
        assert dialect.supports_isolation_level(IsolationLevel.SERIALIZABLE) is True
        assert dialect.supports_isolation_level(IsolationLevel.READ_UNCOMMITTED) is True
        for level in (
            IsolationLevel.READ_COMMITTED,
            IsolationLevel.REPEATABLE_READ,
            IsolationLevel.SNAPSHOT,
        ):
            assert dialect.supports_isolation_level(level) is False, level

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
    def test_dummy_claims_every_level(self):
        dialect = DummyDialect()
        for level in IsolationLevel:
            assert dialect.supports_isolation_level(level) is True, level
