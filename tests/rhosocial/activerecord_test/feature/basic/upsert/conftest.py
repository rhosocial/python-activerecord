# tests/rhosocial/activerecord_test/feature/basic/upsert/conftest.py
"""Use the shared upsert suggestion environment for the contract bridge.

The model-level tests in this directory own their in-memory backend; the
contract needs the testsuite's suggestion chain, which publishes ``dialect``
on top of this tree's ``backend_scenario``.
"""

from rhosocial.activerecord.testsuite.feature.backend.suggestion.upsert.conftest import *  # noqa: F401,F403,E501
