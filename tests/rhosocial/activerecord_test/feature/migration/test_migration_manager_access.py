# tests/rhosocial/activerecord_test/feature/migration/test_migration_manager_access.py
"""How a model reaches its migration manager, and how that is overridden.

The manager is the operation surface (the ``ActiveQuery`` analogue): the model
only declares, and ``migrator()`` returns a fresh manager bound to it.  A model
may replace the manager class or remove it; removing it does not stop the model
from being read as another model's alter source.
"""

from typing import Optional

import pytest

from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.migration import (
    AsyncTableMigrationManager,
    MigrationManagerDisabledError,
    TableMigrationManager,
)
from rhosocial.activerecord.model import ActiveRecord, AsyncActiveRecord


class Managed(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "managed_items"

    id: Optional[int] = None
    name: Optional[str] = None


class AsyncManaged(AsyncActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "managed_items"

    id: Optional[int] = None
    name: Optional[str] = None


class CustomManager(TableMigrationManager):
    """A user-supplied manager: it overrides one operation."""

    def create_statement(self, **kwargs):
        return super().create_statement(**kwargs)


class WithCustomManager(ActiveRecord):
    __primary_key__ = "id"
    __migration_manager_class__ = CustomManager

    @classmethod
    def table_name(cls) -> str:
        return "managed_items"

    id: Optional[int] = None


class WithoutManager(ActiveRecord):
    __primary_key__ = "id"
    __migration_manager_class__ = None

    @classmethod
    def table_name(cls) -> str:
        return "managed_items"

    id: Optional[int] = None
    name: Optional[str] = None
    note: Optional[str] = None


def test_default_manager_is_the_sync_class():
    manager = Managed.migrator(dialect=SQLiteDialect())
    assert isinstance(manager, TableMigrationManager)
    assert manager.model is Managed


def test_async_model_defaults_to_the_async_class():
    manager = AsyncManaged.migrator(dialect=SQLiteDialect())
    assert isinstance(manager, AsyncTableMigrationManager)


def test_a_model_can_supply_its_own_manager_class():
    manager = WithCustomManager.migrator(dialect=SQLiteDialect())
    assert isinstance(manager, CustomManager)
    assert manager.create_statement().to_sql()[0].startswith("CREATE TABLE")


def test_a_model_can_remove_its_manager():
    with pytest.raises(MigrationManagerDisabledError, match="declares no migration manager"):
        WithoutManager.migrator()


def test_a_managerless_model_is_still_a_valid_alter_counterpart():
    manager = Managed.migrator(dialect=SQLiteDialect())
    plan = manager.alter_table_plan(WithoutManager)
    assert plan.diff.table_diffs


def test_offline_planning_needs_only_a_dialect():
    manager = Managed.migrator(dialect=SQLiteDialect())
    assert manager.create_table_plan().statements
    assert manager.column_definitions()


def test_execution_without_a_backend_is_a_clear_error():
    manager = Managed.migrator(dialect=SQLiteDialect())
    with pytest.raises(RuntimeError, match="no backend"):
        manager.create_table()


def test_the_manager_exposes_partition_maintenance():
    manager = Managed.migrator(dialect=SQLiteDialect())
    partition = manager.partition()
    assert partition.model is Managed
    assert partition.capability().value == "unsupported"
