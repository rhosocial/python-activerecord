# tests/rhosocial/activerecord_test/feature/rules/backend/rule_annotations/test_registry.py
"""The rule registry and the modules that annotate it cannot drift apart.

This tree belongs to the generic backend, so it reads the shared contract
directly instead of importing the implementation-side bridge: the two test
namespaces never share a conftest and never import each other.
"""

import os
from pathlib import Path

# The contract scans this repository's triage baselines too when it is told
# where they are. Point it at this test package from the file's own location,
# so the check is complete whenever it is run, with or without a wrapper.
os.environ.setdefault(
    "ACTIVERECORD_CORE_TESTS", str(Path(__file__).resolve().parents[4])
)

from rhosocial.activerecord.testsuite.feature.rules.contracts.annotations import *  # noqa: E402,F401,F403,E501
