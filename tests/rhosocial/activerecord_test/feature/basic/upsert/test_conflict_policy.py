# tests/rhosocial/activerecord_test/feature/basic/upsert/test_conflict_policy.py
"""The caller's conflict policy: shape, invariants and constructs.

No database is involved: these are the value's own rules, so a bad policy
fails at construction rather than at write time.
"""

from __future__ import annotations

import dataclasses

import pytest

from rhosocial.activerecord.base import ConflictPolicy
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    IsNullPredicate,
    ProposedValue,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import ConflictAction


def test_the_policy_is_a_frozen_value():
    policy = ConflictPolicy.do_nothing()

    assert dataclasses.is_dataclass(policy)
    with pytest.raises(dataclasses.FrozenInstanceError):
        policy.action = ConflictAction.DO_UPDATE


def test_do_nothing_carries_only_a_target():
    policy = ConflictPolicy.do_nothing(target=("owner", "key"))

    assert policy.action is ConflictAction.DO_NOTHING
    assert policy.target == ("owner", "key")
    assert policy.update_columns == ()
    assert policy.update_where is None


def test_do_update_carries_the_columns_whose_proposed_value_is_written_back():
    policy = ConflictPolicy.do_update(
        target=("owner", "key"), update_columns=["expires_at", "version"]
    )

    assert policy.action is ConflictAction.DO_UPDATE
    assert policy.update_columns == ("expires_at", "version")


def test_a_bare_string_is_not_a_field_list():
    with pytest.raises(TypeError):
        ConflictPolicy.do_nothing(target="owner_key")
    with pytest.raises(TypeError):
        ConflictPolicy.do_update(update_columns="expires_at")


def test_duplicate_or_empty_field_names_are_rejected():
    with pytest.raises(ValueError):
        ConflictPolicy.do_nothing(target=("owner", "owner"))
    with pytest.raises(ValueError):
        ConflictPolicy.do_nothing(target=("owner", ""))
    with pytest.raises(ValueError):
        ConflictPolicy.do_update(update_columns=("a", "a"))


def test_the_actions_cannot_borrow_each_other_s_fields():
    with pytest.raises(ValueError):
        ConflictPolicy(action=ConflictAction.DO_NOTHING, update_columns=("a",))
    with pytest.raises(ValueError):
        ConflictPolicy(action=ConflictAction.DO_UPDATE)
    with pytest.raises(ValueError):
        ConflictPolicy(
            action=ConflictAction.DO_NOTHING,
            update_where=ComparisonPredicate(
                DummyDialect(), "=", Column(DummyDialect(), "a"), Column(DummyDialect(), "b")
            ),
        )


def test_the_action_must_be_the_enum_not_a_string():
    with pytest.raises(TypeError):
        ConflictPolicy(action="do_nothing")


def test_a_guard_keeps_the_proposed_value_node_for_the_renderer():
    dialect = DummyDialect()
    guard = ComparisonPredicate(
        dialect, ">", ProposedValue(dialect, "version"), Column(dialect, "version")
    )
    policy = ConflictPolicy.do_update(
        target=("owner",), update_columns=("version",), update_where=guard
    )

    assert policy.update_where is guard


def test_a_guard_must_be_a_predicate():
    with pytest.raises(TypeError):
        ConflictPolicy.do_update(update_columns=("a",), update_where="version > 1")


def test_a_constraint_and_a_column_target_are_alternatives():
    with pytest.raises(ValueError):
        ConflictPolicy.do_nothing(target=("owner",), constraint="ux_owner")
    with pytest.raises(TypeError):
        ConflictPolicy.do_nothing(constraint="")

    with pytest.raises(ValueError):
        ConflictPolicy.do_update(
            update_columns=("a",), target=("owner",), constraint="ux_owner"
        )


def test_a_target_predicate_needs_a_column_target():
    dialect = DummyDialect()
    predicate = IsNullPredicate(dialect, Column(dialect, "item_key"), is_not=True)

    with pytest.raises(ValueError):
        ConflictPolicy.do_nothing(constraint="ux_owner", target_where=predicate)
    with pytest.raises(ValueError):
        ConflictPolicy.do_nothing(target_where=predicate)


def test_a_target_predicate_must_be_a_predicate():
    with pytest.raises(TypeError):
        ConflictPolicy.do_nothing(target=("owner",), target_where="item_key IS NOT NULL")


def test_a_constraint_policy_carries_no_column_target():
    policy = ConflictPolicy.do_update(update_columns=("expires_at",), constraint="ux_owner")

    assert policy.constraint == "ux_owner"
    assert policy.target == ()
    assert policy.target_where is None
