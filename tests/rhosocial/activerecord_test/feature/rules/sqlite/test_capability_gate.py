# tests/rhosocial/activerecord_test/feature/rules/sqlite/test_capability_gate.py
"""SQLite's gate declarations, exercised as a concrete backend.

SQLite lives in the same package as the generic layer, but it is a concrete
backend: its rules are asserted here, beside its other backend rules, not in the
generic ``rules/backend`` subject.
"""

from __future__ import annotations

import pytest

from rhosocial.activerecord.backend.dialect import (
    CapabilitySupport,
    capability_support,
    describe_dialect,
)
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

pytestmark = [pytest.mark.feature]


def test_identity_column_gate_is_declared():
    dialect = SQLiteDialect()
    entry = describe_dialect(dialect)["groups"]["generic:identity_column"]
    assert entry["classification"] == "gate"
    assert entry["master_gate"] == "supports_identity_column"
    assert entry["gate_validator"] == "validate_identity_clause"
    assert entry["gate_open"] is False


def test_closed_identity_gate_is_gated_not_absent():
    dialect = SQLiteDialect()
    assert capability_support(dialect, "generic:identity_column") is CapabilitySupport.GATED
