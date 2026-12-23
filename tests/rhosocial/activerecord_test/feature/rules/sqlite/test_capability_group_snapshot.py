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


def test_extension_groups_gate_on_their_own_feature_probe():
    """Each SQLite extension answers one question; that probe is its gate."""
    snapshot = _snapshot()

    for group, validator in (
        ("sqlite:fts5", "validate_fts5_gate"),
        ("sqlite:geopoly", "validate_geopoly_gate"),
        ("sqlite:rtree", "validate_rtree_gate"),
        ("sqlite:reindex", "validate_reindex_gate"),
    ):
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_switch == "supports_" + group.split(":")[1]
        assert info.gate_validator == validator


def test_renamed_sqlite_domains_resolve_their_derived_gate():
    """The group id is the probe's name, so no alias switch is needed."""
    snapshot = _snapshot()

    expectations = (
        (
            "sqlite:database_assigned_integer_column",
            "supports_database_assigned_integer_column",
            "validate_database_assigned_integer_column_gate",
        ),
        (
            "sqlite:transactional_ddl",
            "supports_transactional_ddl",
            "validate_transactional_ddl_gate",
        ),
    )
    for group, switch, validator in expectations:
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_switch == switch
        assert info.gate_validator == validator


def test_sqlite_statement_modules_are_containers():
    """Catch-all statement modules hold finer domains and answer no single gate."""
    snapshot = _snapshot()

    for group in (
        "sqlite:dialect",
        "sqlite:introspection",
        "sqlite:ddl_view",
        "sqlite:dml",
        "sqlite:types",
        "sqlite:maintenance",
    ):
        info = snapshot.group_info[group]
        assert info.kind == "container"
        assert info.classification == "container"
        assert info.gate_switch is None


def test_sqlite_multi_option_domains_declare_no_group_gate():
    """No single probe answers these domains; members answer independently."""
    snapshot = _snapshot()

    for group in (
        "sqlite:datetime",
        "sqlite:virtual_table",
        "sqlite:explain",
        "sqlite:transaction",
    ):
        info = snapshot.group_info[group]
        assert info.classification == "none"
        assert info.gate_switch is None
        assert info.gate_validator is None
