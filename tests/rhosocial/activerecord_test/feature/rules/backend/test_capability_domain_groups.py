# tests/rhosocial/activerecord_test/feature/rules/backend/test_capability_domain_groups.py
"""The generic layer's domain and container declarations, exercised synthetically.

These tests describe the shape the framework now declares, without instantiating
a backend dialect: a group's stable id, its kind, its gate switch, its gate
validator and whether the gate is open. A concrete backend's answers are
asserted where that backend lives.

The subjects here are the three shapes the migration introduced:

* a renamed group (``sequence``) and a split group (``returning_*``);
* a module carrying four domains plus one container (``introspection``);
* statement containers that must not be mistaken for domains.
"""

from __future__ import annotations

import pytest

from rhosocial.activerecord.backend.dialect import snapshot_dialect
from rhosocial.activerecord.backend.dialect.capability_surface import group_for_provider
from rhosocial.activerecord.backend.dialect.mixins import (
    AutoIncrementColumnMixin,
    ConstraintMixin,
    DMLMixin,
    FilterClauseMixin,
    ILIKEMixin,
    IntrospectionMixin,
    JoinMixin,
    MergeMixin,
    OrderedSetAggregationMixin,
    PredicateMixin,
    QualifyClauseMixin,
    RelationSourceMixin,
    ReturningMixin,
    SequenceMixin,
    TableMixin,
    TemporalTableMixin,
    TransactionalDDLMixin,
    TruncateMixin,
    UpsertMixin,
)

pytestmark = [pytest.mark.feature]


class SequenceProbe(SequenceMixin):
    name = "sequence-probe"

    def supports_sequence(self) -> bool:
        return True


class ReturningProbe(ReturningMixin):
    name = "returning-probe"

    def supports_returning_insert(self) -> bool:
        return True

    def supports_returning_update(self) -> bool:
        return True

    def supports_returning_delete(self) -> bool:
        return False


class IntrospectionProbe(IntrospectionMixin):
    name = "introspection-probe"

    def supports_structure(self) -> bool:
        return True

    def supports_operational_stats(self) -> bool:
        return False

    def supports_data_profile(self) -> bool:
        return True

    def supports_ddl_extraction(self) -> bool:
        return False


class GatedProbe(
    ILIKEMixin, FilterClauseMixin, OrderedSetAggregationMixin, QualifyClauseMixin, UpsertMixin
):
    name = "gated-probe"

    def supports_ilike(self) -> bool:
        return True

    def supports_filter_clause(self) -> bool:
        return True

    def supports_ordered_set_aggregation(self) -> bool:
        return True

    def supports_qualify_clause(self) -> bool:
        return True

    def supports_upsert(self) -> bool:
        return True


def test_sequence_module_reports_the_stable_group_id():
    """``ddl_sequence.py`` owns ``generic:sequence``, not ``generic:ddl_sequence``."""
    assert group_for_provider(SequenceMixin) == "generic:sequence"

    info = snapshot_dialect(SequenceProbe(), "probe").group_info["generic:sequence"]
    assert info.kind == "domain"
    assert info.classification == "gate"
    assert info.gate_switch == "supports_sequence"
    assert info.gate_validator == "validate_create_sequence_supported"
    assert info.gate_open is True


def test_returning_splits_into_three_gated_domains_and_one_container():
    """RETURNING's statement decision is per domain; its options are a container."""
    snapshot = snapshot_dialect(ReturningProbe(), "probe")

    container = snapshot.group_info["generic:returning"]
    assert container.kind == "container"
    assert container.classification == "container"
    assert container.gate_switch is None
    assert container.gate_validator is None

    for group, switch, open_value in (
        ("generic:returning_insert", "supports_returning_insert", True),
        ("generic:returning_update", "supports_returning_update", True),
        ("generic:returning_delete", "supports_returning_delete", False),
    ):
        info = snapshot.group_info[group]
        assert info.kind == "domain"
        assert info.classification == "gate"
        assert info.gate_switch == switch
        assert info.gate_validator == "validate_" + group.split(":")[1] + "_gate"
        assert info.gate_open is open_value


def test_introspection_four_domains_and_container_are_distinct_groups():
    """One module, four domains and one container that answers no single gate."""
    snapshot = snapshot_dialect(IntrospectionProbe(), "probe")

    container = snapshot.group_info["generic:introspection"]
    assert container.kind == "container"
    assert container.classification == "container"
    assert container.gate_switch is None

    expectations = (
        ("generic:structure", "supports_structure", "validate_structure_gate", True),
        (
            "generic:operational_stats",
            "supports_operational_stats",
            "validate_operational_stats_gate",
            False,
        ),
        ("generic:data_profile", "supports_data_profile", "validate_data_profile_gate", True),
        (
            "generic:ddl_extraction",
            "supports_ddl_extraction",
            "validate_ddl_extraction_gate",
            False,
        ),
    )
    for group, switch, validator, open_value in expectations:
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_switch == switch
        assert info.gate_validator == validator
        assert info.gate_open is open_value


def test_statement_mixins_are_containers_not_domains():
    """DML and DDL statement groups hold finer domains; they are not domains."""
    snapshot = snapshot_dialect(ProbeWithStatements(), "probe")

    for group in ("generic:dml", "generic:ddl_table"):
        info = snapshot.group_info[group]
        assert info.kind == "container"
        assert info.classification == "container"
        assert info.gate_switch is None


class ProbeWithStatements(DMLMixin, TableMixin):
    name = "statement-probe"


class TruncateProbe(TruncateMixin):
    name = "truncate-probe"

    def supports_truncate(self) -> bool:
        return True


class UngatedProbe(PredicateMixin, RelationSourceMixin):
    name = "ungated-probe"


def test_truncate_reuses_its_existing_one_check_validator():
    """A group that already had a one-check validator points the gate at it."""
    info = snapshot_dialect(TruncateProbe(), "probe").group_info["generic:truncate"]
    assert info.classification == "gate"
    assert info.gate_switch == "supports_truncate"
    assert info.gate_validator == "validate_truncate_support"
    assert info.gate_open is True


def test_declared_ungated_domains_report_none():
    """A domain with no version/config dimension declares no master gate."""
    snapshot = snapshot_dialect(UngatedProbe(), "probe")

    for group in ("generic:predicate", "generic:relation_source"):
        info = snapshot.group_info[group]
        assert info.classification == "none"
        assert info.gate_switch is None
        assert info.gate_validator is None


def test_named_gated_groups_resolve_a_one_check_validator():
    """The five named groups declare a derived ``validate_<group>_gate``."""
    snapshot = snapshot_dialect(GatedProbe(), "probe")

    for group in (
        "generic:ilike",
        "generic:filter_clause",
        "generic:ordered_set_aggregation",
        "generic:qualify_clause",
        "generic:upsert",
    ):
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_validator == "validate_" + group.split(":")[1] + "_gate"
        assert info.gate_switch == "supports_" + group.split(":")[1]
        assert info.gate_open is True


class RenamedGateProbe(
    AutoIncrementColumnMixin, MergeMixin, TemporalTableMixin, TransactionalDDLMixin
):
    name = "renamed-gate-probe"

    def supports_auto_increment_column(self) -> bool:
        return True

    def supports_merge_statement(self) -> bool:
        return True

    def supports_temporal_tables(self) -> bool:
        return True

    def supports_transactional_ddl(self) -> bool:
        return True


def test_groups_are_addressed_by_the_probe_they_gate():
    """A renamed group's id is the probe's own name, so the derived gate matches."""
    snapshot = snapshot_dialect(RenamedGateProbe(), "probe")

    expectations = (
        ("generic:auto_increment_column", "supports_auto_increment_column"),
        ("generic:merge_statement", "supports_merge_statement"),
        ("generic:temporal_tables", "supports_temporal_tables"),
        ("generic:transactional_ddl", "supports_transactional_ddl"),
    )
    for group, switch in expectations:
        info = snapshot.group_info[group]
        assert info.classification == "gate"
        assert info.gate_switch == switch
        assert info.gate_validator.startswith("validate_")
        assert info.gate_open is True


class UngatedDomainProbe(ConstraintMixin, JoinMixin):
    name = "ungated-domain-probe"


def test_multi_switch_domains_declare_no_group_gate():
    """A domain whose members answer independently has no one master gate."""
    snapshot = snapshot_dialect(UngatedDomainProbe(), "probe")

    for group in ("generic:constraint", "generic:join"):
        info = snapshot.group_info[group]
        assert info.classification == "none"
        assert info.gate_switch is None
        assert info.gate_validator is None
