# tests/rhosocial/activerecord_test/feature/rules/backend/rule_annotations/test_registry.py
"""The rule registry and the modules that annotate it cannot drift apart.

This tree belongs to the generic backend, so it reads the shared contract
directly instead of importing the implementation-side bridge: the two test
namespaces never share a conftest and never import each other.
"""

from rhosocial.activerecord.testsuite.feature.rules.contracts.annotations import *  # noqa: F401,F403,E501

