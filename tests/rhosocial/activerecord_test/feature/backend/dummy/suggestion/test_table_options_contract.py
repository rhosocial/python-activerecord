# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_table_options_contract.py
"""Run the shared suggestion contract against the Dummy dialect."""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.table_options.test_table_options_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def table_options_dialect(dummy_dialect):
    """The Dummy dialect is the contract stand-in."""
    return dummy_dialect
