# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_generated_key_contract.py
"""Run the shared suggestion contract against the Dummy dialect."""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.generated_key.test_generated_key_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def generated_key_dialect(dummy_dialect):
    """The Dummy dialect is the contract stand-in."""
    return dummy_dialect
