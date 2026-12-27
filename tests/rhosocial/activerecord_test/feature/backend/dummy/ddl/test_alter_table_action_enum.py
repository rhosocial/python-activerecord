# tests/rhosocial/activerecord_test/feature/backend/dummy/ddl/test_alter_table_action_enum.py
"""``AlterTableActionType`` is the closed vocabulary of ALTER TABLE action words.

Every core action subclass declares its kind by assigning an enum member, never
a bare string, and the enum's core-owned members correspond one-to-one with
the core subclasses. The vendor-owned members are reserved for the backends
that render them.
"""
import pytest

from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AddColumnAction,
    AddIndexAction,
    AddTableConstraintAction,
    AlterColumnAction,
    AlterConstraintAction,
    AlterTableAction,
    AlterTableActionType,
    ChangeColumnAction,
    DropColumnAction,
    DropIndexAction,
    DropTableConstraintAction,
    ModifyColumnAction,
    RenameColumnAction,
    RenameTableAction,
    ValidateConstraintAction,
)

CORE_ACTION_CLASSES = (
    AddColumnAction,
    DropColumnAction,
    AlterColumnAction,
    AddTableConstraintAction,
    DropTableConstraintAction,
    AlterConstraintAction,
    ValidateConstraintAction,
    RenameColumnAction,
    RenameTableAction,
    AddIndexAction,
    DropIndexAction,
    ModifyColumnAction,
    ChangeColumnAction,
)

BACKEND_OWNED_MEMBERS = frozenset(
    {
        AlterTableActionType.RENAME_INDEX,
        AlterTableActionType.ORDER_BY,
        AlterTableActionType.FORCE,
        AlterTableActionType.DISCARD_TABLESPACE,
        AlterTableActionType.IMPORT_TABLESPACE,
        AlterTableActionType.SET_GENERATED,
        AlterTableActionType.RESTART_IDENTITY,
        AlterTableActionType.SET_INCREMENT,
        AlterTableActionType.DROP_IDENTITY,
        AlterTableActionType.SET_POSITION,
        AlterTableActionType.SET_COMPUTED_BY,
    }
)


def test_core_subclasses_each_declare_an_enum_member():
    for action_class in CORE_ACTION_CLASSES:
        declared = action_class.__dict__.get("action_type")
        assert isinstance(declared, AlterTableActionType), (
            f"{action_class.__name__} must declare an AlterTableActionType member, "
            f"got {declared!r}"
        )


def test_core_members_map_one_to_one_with_core_subclasses():
    core_owned = set(AlterTableActionType) - BACKEND_OWNED_MEMBERS
    declared = {action_class.action_type for action_class in CORE_ACTION_CLASSES}

    assert len(CORE_ACTION_CLASSES) == len(declared)
    assert declared == core_owned


def test_every_direct_subclass_is_accounted_for():
    module = CORE_ACTION_CLASSES[0].__module__
    direct = {
        cls
        for cls in AlterTableAction.__subclasses__()
        if cls.__module__ == module
    }

    assert direct == set(CORE_ACTION_CLASSES)


def test_vendor_members_are_distinct_and_carry_their_word():
    all_members = list(AlterTableActionType)
    values = [member.value for member in all_members]

    assert len(values) == len(set(values))
    for member in BACKEND_OWNED_MEMBERS:
        assert member.value == member.value.upper()
        assert member.value


@pytest.mark.parametrize("member", list(AlterTableActionType))
def test_member_is_its_word(member):
    assert isinstance(member, str)
    assert member == member.value
