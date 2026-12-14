# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_change_point_contract.py
"""Run the shared suggestion contract against the Dummy dialect."""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.change_points.test_change_point_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def change_point_dialect(dummy_dialect):
    """The Dummy dialect is the contract stand-in."""
    return dummy_dialect
