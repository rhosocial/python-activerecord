# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_string_concatenation_contract.py
"""Run the shared suggestion contract against the Dummy dialect."""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.string_concatenation.test_string_concatenation_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def string_concatenation_dialect(dummy_dialect):
    """The Dummy dialect is the contract stand-in."""
    return dummy_dialect
