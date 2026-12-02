# tests/rhosocial/activerecord_test/feature/rules/sqlite/test_capability_group_snapshot.py
"""SQLite's resolved group names and classifications, as a concrete backend.

SQLite lives in the same package as the generic layer, but it is a concrete
backend: its surface is asserted here, beside its other backend rules. What the
generic vocabulary declares is covered synthetically under ``rules/backend``.
"""

from __future__ import annotations

import pytest

from rhosocial.activerecord.backend.dialect import snapshot_dialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

pytestmark = [pytest.mark.feature]


def _snapshot():
    return snapshot_dialect(SQLiteDialect(), "sqlite")


def _component_group(snapshot, member: str) -> str:
    for group, members in snapshot.groups.items():
        if member in members:
            return group
    raise AssertionError(f"{member!r} resolves to no group")


def test_sequence_group_is_renamed_and_sqlite_declines_it():
    """SQLite declares no sequence object, so neither sequence group forms.

    The rename is visible from the other side: ``generic:ddl_sequence`` no
    longer exists anywhere, and SQLite's bare ``supports_sequence`` answer
    still resolves, under the dialect's own group, as ``False``.
    """
    snapshot = _snapshot()

    assert "generic:ddl_sequence" not in snapshot.groups
    assert "generic:sequence" not in snapshot.groups

    group = _component_group(snapshot, "supports_sequence")
    assert group == "sqlite:dialect"
    assert snapshot.groups[group]["supports_sequence"].value is False


def test_returning_groups_are_three_gated_domains_plus_a_container():
    """SQLite composes the RETURNING aggregate and answers all three domains."""
    snapshot = _snapshot()

    container = snapshot.group_info["generic:returning"]
    assert container.kind == "container"
    assert container.classification == "container"
    assert container.gate_switch is None

    for domain in ("insert", "update", "delete"):
        group = f"generic:returning_{domain}"
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_switch == f"supports_returning_{domain}"
        assert info.gate_validator == f"validate_returning_{domain}_gate"
        assert info.gate_open is True

        formatter = f"format_{domain}_returning_clause"
        assert snapshot.groups[group][formatter].role == "formatter"


def test_introspection_container_and_four_domain_classifications():
    """SQLite answers structure and data profile, and refuses the other two."""
    snapshot = _snapshot()

    container = snapshot.group_info["generic:introspection"]
    assert container.kind == "container"
    assert container.classification == "container"
    assert container.gate_switch is None

    expectations = (
        ("generic:structure", "validate_structure_gate", True),
        ("generic:operational_stats", "validate_operational_stats_gate", False),
        ("generic:data_profile", "validate_data_profile_gate", True),
        ("generic:ddl_extraction", "validate_ddl_extraction_gate", False),
    )
    for group, validator, open_value in expectations:
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_validator == validator
        assert info.gate_open is open_value

    assert "sqlite:introspection" in snapshot.groups
