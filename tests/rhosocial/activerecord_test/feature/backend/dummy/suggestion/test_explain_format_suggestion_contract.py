# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_explain_format_suggestion_contract.py
"""Run the shared EXPLAIN-format suggestion contract against the Dummy dialect.

The Dummy dialect is the contract stand-in and needs no server, so the
suggestion family's database-backed conftest is not bridged here: the two
fixtures the contract asks for are provided directly.
"""

import pytest

from rhosocial.activerecord.testsuite.feature.backend.suggestion.explain_format.test_explain_format_contract import *  # noqa: F401,F403,E501


@pytest.fixture
def explain_format_dialect(dummy_dialect):
    """The Dummy dialect, which advertises every EXPLAIN format."""
    return dummy_dialect


@pytest.fixture
def explain_format_version_dialects():
    """No historical versions: the C10 matrix stays with versioned backends."""
    return ()
