# tests/rhosocial/activerecord_test/feature/backend/dialect/test_partition_capability.py
"""The partition capability vocabulary and its derivation from the switches.

The three-way mode is a *consumer-side* classification: no dialect method
answers it, so the switches are the only declaration and
``resolve_partition_capability`` the only derivation. These tests pin both
halves -- the vocabulary itself, and the derivation's every branch including
the fail-closed default.
"""

import inspect

import pytest

from rhosocial.activerecord.backend.dialect import PartitionCapability
from rhosocial.activerecord.backend.dialect.mixins import PartitionMixin
from rhosocial.activerecord.backend.dialect.partition_capability import (
    resolve_partition_capability,
)
from rhosocial.activerecord.backend.dialect.protocols import PartitionSupport
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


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


class _AutomaticDialect(PartitionMixin):
    """A dialect the engine partitions on its own, with no partition DDL."""

    def supports_table_partitioning(self) -> bool:
        return False

    def supports_automatic_partitioning(self) -> bool:
        return True


class _DecliningDialect(PartitionMixin):
    """A dialect without partitioning of any kind."""


class _NoSwitches:
    """A target that exposes neither switch -- the fail-closed case."""


@pytest.mark.parametrize(
    ("dialect", "expected"),
    [
        (_DeclaringDialect(), PartitionCapability.NATIVE),
        (_AutomaticDialect(), PartitionCapability.AUTOMATIC),
        (_DecliningDialect(), PartitionCapability.UNSUPPORTED),
        (_NoSwitches(), PartitionCapability.UNSUPPORTED),
    ],
    ids=["native", "automatic", "declining", "no-switches"],
)
def test_derivation_covers_every_branch(dialect, expected):
    """One resolution per real situation, and a safe default for the rest."""
    assert resolve_partition_capability(dialect) is expected


def test_native_wins_over_automatic():
    """Addressable partition DDL is the stronger fact when both are true."""

    class _Both(PartitionMixin):
        def supports_table_partitioning(self) -> bool:
            return True

        def supports_automatic_partitioning(self) -> bool:
            return True

    assert resolve_partition_capability(_Both()) is PartitionCapability.NATIVE


@pytest.mark.parametrize("dialect_cls", [DummyDialect, SQLiteDialect], ids=lambda c: c.__name__)
def test_existing_dialects_keep_their_answer(dialect_cls):
    """No existing backend changes its answer; none needs to be edited."""
    dialect = dialect_cls()
    expected = (
        PartitionCapability.NATIVE
        if dialect.supports_table_partitioning()
        else PartitionCapability.UNSUPPORTED
    )
    assert resolve_partition_capability(dialect) is expected


def test_automatic_switch_defaults_to_false():
    """The unconfigured mixin partitions nothing, automatically or not."""
    assert PartitionMixin().supports_automatic_partitioning() is False
    assert PartitionMixin().supports_table_partitioning() is False


def test_switch_is_not_derivable_from_the_other():
    """AUTOMATIC is its own fact: the boolean alone cannot produce it."""
    dialect = _AutomaticDialect()
    assert dialect.supports_automatic_partitioning() is True
    assert dialect.supports_table_partitioning() is False


def test_protocol_declares_the_switch_and_returns_bool():
    """Conformance tests have a name to check, with a bool return type."""
    assert "supports_automatic_partitioning" in PartitionSupport.__dict__
    signature = inspect.signature(PartitionSupport.supports_automatic_partitioning)
    assert signature.return_annotation is bool


def test_protocol_and_mixin_signatures_agree():
    """The mixin remains a structural implementation of the protocol."""
    assert isinstance(PartitionMixin(), PartitionSupport)
    for name in (
        "supports_automatic_partitioning",
        "supports_table_partitioning",
    ):
        assert inspect.signature(getattr(PartitionMixin, name)) == inspect.signature(
            getattr(PartitionSupport, name)
        )
