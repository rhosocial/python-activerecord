# tests/rhosocial/activerecord_test/feature/backend/dialect/test_partition_capability.py
"""The partition capability vocabulary and its probe-based derivation.

``PartitionCapability`` restates two independent booleans as three situations.
The three-way answer is *derived* by the migration layer from the dialect's own
probes -- there is no ``partition_capability()`` method any more, so a dialect
that answers the probes honestly keeps its old meaning without being edited.
"""

import inspect

import pytest

from rhosocial.activerecord.backend.dialect import PartitionCapability
from rhosocial.activerecord.backend.dialect.mixins import PartitionMixin
from rhosocial.activerecord.backend.dialect.protocols import PartitionSupport
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import PartitionStrategy
from rhosocial.activerecord.migration import MigrationContext

from support.partition_requests import request_for


def test_members_are_the_three_possible_relationships():
    """One member per real-world relationship, in the documented order."""
    assert [member.name for member in PartitionCapability] == [
        "NATIVE",
        "AUTOMATIC",
        "UNSUPPORTED",
    ]
    assert {member.value for member in PartitionCapability} == {
        "native",
        "automatic",
        "unsupported",
    }


def test_members_are_strings():
    """String-valued so they serialize without a custom encoder."""
    for member in PartitionCapability:
        assert isinstance(member, str)
        assert str(member) == member.value


def test_automatic_is_constructible_from_its_value():
    """AUTOMATIC is a real member, not documentation-only."""
    assert PartitionCapability("automatic") is PartitionCapability.AUTOMATIC


def test_automatic_compares_as_its_string_and_differs_from_other_members():
    """Comparable both as an enum member and as the plain string value."""
    assert PartitionCapability.AUTOMATIC == "automatic"
    assert PartitionCapability.AUTOMATIC != PartitionCapability.NATIVE
    assert PartitionCapability.AUTOMATIC != PartitionCapability.UNSUPPORTED
    assert PartitionCapability("automatic") is PartitionCapability("automatic")


class _DeclaringDialect(PartitionMixin):
    """A dialect that renders addressable partition DDL."""

    def supports_table_partitioning(self) -> bool:
        return True


class _DecliningDialect(PartitionMixin):
    """A dialect without partitioning."""

    def supports_table_partitioning(self) -> bool:
        return False


class _AutomaticDialect(PartitionMixin):
    """Storage is partitioned by the engine; there is no DDL to target."""

    def supports_table_partitioning(self) -> bool:
        return False

    def supports_automatic_partitioning(self) -> bool:
        return True


class _Backend:
    def __init__(self, dialect):
        self.dialect = dialect

    def execute(self, sql, params=None, options=None):
        pass


def _capability(dialect):
    """Derive the three-way answer the way the migration layer does."""
    return MigrationContext(_Backend(dialect))._partition_capability()


def test_true_probe_maps_to_native():
    """A ``True`` boolean keeps its old meaning: native, targetable partitions."""
    assert _capability(_DeclaringDialect()) is PartitionCapability.NATIVE


def test_false_probe_maps_to_unsupported():
    """A ``False`` boolean keeps its old meaning: no partitioning."""
    assert _capability(_DecliningDialect()) is PartitionCapability.UNSUPPORTED


def test_unconfigured_mixin_partitions_nothing():
    """The unconfigured mixin partitions nothing."""
    assert _capability(PartitionMixin()) is PartitionCapability.UNSUPPORTED


def test_automatic_probe_wins_over_the_boolean():
    """Engine-managed storage is engine-managed, even if the boolean lies."""
    assert _capability(_AutomaticDialect()) is PartitionCapability.AUTOMATIC


def test_target_without_either_probe_is_unsupported():
    """No DDL is ever invented for an unknown backend."""

    class _Silent:
        pass

    assert _capability(_Silent()) is PartitionCapability.UNSUPPORTED


@pytest.mark.parametrize("dialect_cls", [DummyDialect, SQLiteDialect], ids=lambda c: c.__name__)
def test_existing_dialects_keep_their_answer(dialect_cls):
    """No existing backend changes its answer; none needs to be edited."""
    dialect = dialect_cls()
    expected = (
        PartitionCapability.NATIVE
        if dialect.supports_table_partitioning()
        else PartitionCapability.UNSUPPORTED
    )
    assert _capability(dialect) is expected
    assert dialect.supports_automatic_partitioning() is False


def test_capability_is_not_a_dialect_method_any_more():
    """The derivation lives in the migration layer, not on the dialect."""
    for dialect in (PartitionMixin(), DummyDialect(), SQLiteDialect()):
        assert not hasattr(dialect, "partition_capability")
    assert "partition_capability" not in vars(PartitionSupport)
    assert not hasattr(PartitionMixin, "partition_capability")


def test_automatic_probe_is_declared_and_returns_a_bool():
    """Conformance tests have a name to check, with the enum as return type."""
    assert "supports_automatic_partitioning" in vars(PartitionSupport)
    signature = inspect.signature(PartitionSupport.supports_automatic_partitioning)
    assert signature.return_annotation is bool


def test_protocol_and_mixin_signatures_agree():
    """The mixin remains a structural implementation of the protocol."""
    assert isinstance(PartitionMixin(), PartitionSupport)
    assert inspect.signature(PartitionMixin.supports_automatic_partitioning) == inspect.signature(
        PartitionSupport.supports_automatic_partitioning
    )


def test_automatic_capability_never_reaches_a_suggestion():
    """An AUTOMATIC target short-circuits before any suggestion is consulted."""
    calls = []

    class _AutomaticWithProtocol(_AutomaticDialect):
        def suggest_partition_maintenance(self, request):
            calls.append(request)
            raise AssertionError("an engine-managed backend has nothing to suggest")

    ctx = MigrationContext(_Backend(_AutomaticWithProtocol()))
    request = request_for("add", PartitionStrategy.RANGE)
    outcome = ctx.plan_partition_change("add", request)
    assert outcome.capability is PartitionCapability.AUTOMATIC
    assert outcome.applicable is False
    assert calls == []