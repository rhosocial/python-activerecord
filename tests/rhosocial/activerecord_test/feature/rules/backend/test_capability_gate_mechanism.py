# tests/rhosocial/activerecord_test/feature/rules/backend/test_capability_gate_mechanism.py
"""The gate mechanism, exercised with synthetic groups.

These tests describe how a group declares a master gate and how the snapshot
answers the four-valued question. They do not instantiate any real backend
dialect: the generic layer owns the mechanism, and a concrete backend's
declarations are asserted where that backend lives.
"""

from __future__ import annotations

import pytest

from rhosocial.activerecord.backend.dialect import (
    CapabilitySupport,
    capability_support,
    describe_dialect,
    snapshot_dialect,
)

pytestmark = [pytest.mark.feature]


class GateProbeMixin:
    """A gated domain: gate switch, gate validator and one formatter."""

    __capability_gate__ = True

    def supports_gate_probe(self) -> bool:
        return True

    def validate_gate_probe_gate(self, expr) -> bool:
        return True

    def format_gate_probe(self, expr):
        return "probe", ()


class UngatedProbeMixin:
    """A domain that declares, explicitly, that it has no gate."""

    __capability_gate__ = False

    def supports_ungated_probe(self) -> bool:
        return True

    def format_ungated_probe(self, expr):
        return "ungated", ()


class ContainerProbeMixin:
    """A container: it holds members but answers no single capability question."""

    __capability_kind__ = "container"

    def format_container_probe(self, expr):
        return "container", ()


class GateProbeDialect(GateProbeMixin, UngatedProbeMixin, ContainerProbeMixin):
    name = "gate-probe"


class ClosedGateDialect(GateProbeDialect):
    """The same composition with the gate switch closed."""

    def supports_gate_probe(self) -> bool:
        return False


def _group_of(dialect, member: str) -> str:
    snapshot = snapshot_dialect(dialect, "probe")
    for group, members in snapshot.groups.items():
        if member in members:
            return group
    raise AssertionError(f"{member!r} is not in any group")


def test_gated_group_exposes_derived_gate_and_validator():
    dialect = GateProbeDialect()
    group = _group_of(dialect, "supports_gate_probe")
    info = snapshot_dialect(dialect, "probe").group_info[group]
    assert info.classification == "gate"
    assert info.gate_switch == "supports_gate_probe"
    assert info.gate_validator == "validate_gate_probe_gate"
    assert info.gate_open is True


def test_ungated_group_is_explicitly_classified():
    dialect = GateProbeDialect()
    group = _group_of(dialect, "supports_ungated_probe")
    info = snapshot_dialect(dialect, "probe").group_info[group]
    assert info.classification == "none"
    assert info.gate_switch is None
    assert info.gate_validator is None


def test_container_is_not_a_domain():
    dialect = GateProbeDialect()
    group = _group_of(dialect, "format_container_probe")
    info = snapshot_dialect(dialect, "probe").group_info[group]
    assert info.kind == "container"
    assert info.classification == "container"
    assert info.gate_switch is None


def test_snapshot_reports_gate_fields_in_describe_dialect():
    dialect = GateProbeDialect()
    report = describe_dialect(dialect)
    group = _group_of(dialect, "supports_gate_probe")
    entry = report["groups"][group]
    assert entry["classification"] == "gate"
    assert entry["master_gate"] == "supports_gate_probe"
    assert entry["gate_validator"] == "validate_gate_probe_gate"
    assert entry["gate_open"] is True


def test_capability_support_is_four_valued():
    dialect = GateProbeDialect()
    group = _group_of(dialect, "supports_gate_probe")
    assert capability_support(dialect, group) is CapabilitySupport.SUPPORTED
    assert capability_support(dialect, "generic:not_a_group") is CapabilitySupport.ABSENT
    assert capability_support(dialect, group, addressable=False) is CapabilitySupport.UNADDRESSABLE


def test_closed_gate_is_gated_not_absent():
    # The gate belongs to the domain's group, not to the overriding dialect's
    # derived group; the group name is the one the base composition declares.
    group = _group_of(GateProbeDialect(), "supports_gate_probe")
    dialect = ClosedGateDialect()
    assert capability_support(dialect, group) is CapabilitySupport.GATED
    assert snapshot_dialect(dialect, "probe").group_info[group].gate_open is False
