# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_isolation_levels_contract.py
"""Run the shared suggestion contract against the Dummy dialect."""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.isolation_levels.test_isolation_levels_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def isolation_levels_dialect(dummy_dialect):
    """The Dummy dialect is the contract stand-in."""
    return dummy_dialect
