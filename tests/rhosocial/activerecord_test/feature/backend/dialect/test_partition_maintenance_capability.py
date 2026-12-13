# tests/rhosocial/activerecord_test/feature/backend/dialect/test_partition_maintenance_capability.py
"""Partition-maintenance capabilities and the table-lifecycle suggestions."""

import pytest

from rhosocial.activerecord.backend.dialect.capability_surface import snapshot_dialect
from rhosocial.activerecord.backend.dialect.mixins import (
    CreateTableMixin,
    DropTableMixin,
    PartitionMaintenanceMixin,
    PartitionMixin,
    SubpartitionMaintenanceMixin,
)
from rhosocial.activerecord.backend.dialect.protocols import (
    PartitionMaintenanceSupport,
    PartitionSupport,
    SubpartitionMaintenanceSupport,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    CreateTableRequest,
    CreateTableSuggestion,
    DropTableRequest,
    DropTableSuggestion,
    PartitionOperation,
    PartitionRequest,
    PartitionStrategy,
    PartitionTableDropSuggestion,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    CreateTableSuggestionSupport,
    DropTableSuggestionSupport,
    PartitionTableDropSuggestionSupport,
)

PARENT_PROBES = (
    "supports_add_partition",
    "supports_drop_partition",
    "supports_truncate_partition",
    "supports_detach_partition",
    "supports_attach_partition",
    "supports_exchange_partition",
    "supports_exchange_partition_with_validation",
    "supports_exchange_partition_without_validation",
    "supports_split_partition",
    "supports_merge_partition",
    "supports_coalesce_partition",
    "supports_remove_partitioning",
    "supports_move_partition",
    "supports_analyze_partition",
    "supports_check_partition",
    "supports_optimize_partition",
    "supports_rebuild_partition",
    "supports_repair_partition",
)
SUBPARTITION_PROBES = (
    "supports_add_subpartition",
    "supports_drop_subpartition",
    "supports_split_subpartition",
    "supports_merge_subpartition",
    "supports_move_subpartition",
    "supports_exchange_subpartition",
    "supports_coalesce_subpartition",
)


def test_generic_protocols_declare_the_maintenance_vocabulary():
    for name in PARENT_PROBES:
        assert callable(getattr(PartitionMaintenanceSupport, name))
        assert callable(getattr(PartitionMaintenanceMixin(), name))
    for name in SUBPARTITION_PROBES:
        assert callable(getattr(SubpartitionMaintenanceSupport, name))
        assert callable(getattr(SubpartitionMaintenanceMixin(), name))
    assert isinstance(PartitionMixin(), PartitionSupport)


@pytest.mark.parametrize(
    "dialect",
    [PartitionMaintenanceMixin(), SubpartitionMaintenanceMixin(), DummyDialect(), SQLiteDialect()],
)
def test_unconfigured_partition_maintenance_is_default_negative(dialect):
    names = (
        SUBPARTITION_PROBES
        if type(dialect) is SubpartitionMaintenanceMixin
        else PARENT_PROBES
    )
    for name in names:
        assert getattr(dialect, name)() is False, name


def test_partition_declaration_group_is_pure():
    """A capability group class owns one group and inherits none of its siblings."""
    declaration = PartitionMixin()
    assert isinstance(declaration, PartitionSupport)
    for name in PARENT_PROBES + SUBPARTITION_PROBES:
        assert not hasattr(declaration, name), name


@pytest.mark.parametrize("dialect_cls", [DummyDialect, SQLiteDialect])
def test_capability_snapshot_uses_independent_groups(dialect_cls):
    snapshot = snapshot_dialect(dialect_cls(), dialect_cls.__name__)
    assert {
        "generic:partition_maintenance",
        "generic:subpartition_maintenance",
        "generic:create_table",
        "generic:drop_table",
    } <= set(snapshot.groups)
    assert "supports_add_partition" in snapshot.groups["generic:partition_maintenance"]
    assert "supports_add_subpartition" in snapshot.groups["generic:subpartition_maintenance"]


def test_table_capability_mixins_remain_composed_by_table_mixin():
    from rhosocial.activerecord.backend.dialect.mixins import TableMixin

    table = TableMixin()
    assert isinstance(table, CreateTableMixin)
    assert isinstance(table, DropTableMixin)
    assert table.supports_create_table() is True
    assert table.supports_drop_table() is True


@pytest.mark.parametrize("dialect", [DummyDialect(), SQLiteDialect()])
def test_inline_create_and_drop_answers_are_capability_derived(dialect):
    assert isinstance(dialect, CreateTableSuggestionSupport)
    assert isinstance(dialect, DropTableSuggestionSupport)
    assert isinstance(dialect, PartitionTableDropSuggestionSupport)

    table = Table(dialect, "orders")
    create = dialect.suggest_create_table(CreateTableRequest(table=table))
    assert type(create) is CreateTableSuggestion
    assert create.status is SuggestionAnswerStatus.SATISFIED
    assert create.state is SuggestionValueState.ABSORBED
    assert create.inline is True
    assert create.transactional_ddl is dialect.supports_transactional_ddl()
    assert create.statements == ()

    drop = dialect.suggest_drop_table(DropTableRequest(table=table))
    assert type(drop) is DropTableSuggestion
    assert drop.status is SuggestionAnswerStatus.SATISFIED
    assert drop.state is SuggestionValueState.VALUED
    assert drop.inline is True
    assert drop.transactional_ddl is dialect.supports_transactional_ddl()
    assert drop.statements[0].to_sql()[0]

    request = PartitionRequest.for_table_drop(PartitionStrategy.RANGE, table=table)
    partition_drop = dialect.suggest_partition_table_drop(request)
    assert type(partition_drop) is PartitionTableDropSuggestion
    assert partition_drop.state is SuggestionValueState.VALUED
    assert [operation.to_sql() for operation in partition_drop.operations] == [
        statement.to_sql() for statement in drop.statements
    ]


def test_drop_without_a_table_is_an_explicit_refusal():
    dialect = SQLiteDialect()
    request = PartitionRequest.for_table_drop(PartitionStrategy.RANGE)
    answer = dialect.suggest_partition_table_drop(request)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.operations == ()
    assert answer.alternatives == (PartitionOperation.TABLE_DROP,)


def test_sqlite_drop_adapter_returns_real_sqlite_sql():
    dialect = SQLiteDialect()
    table = Table(dialect, "orders")
    request = PartitionRequest.for_table_drop(PartitionStrategy.RANGE, table=table)
    answer = dialect.suggest_partition_table_drop(request)
    assert answer.operations[0].to_sql() == ('DROP TABLE "orders"', ())


def test_lifecycle_requests_reject_bare_table_names():
    with pytest.raises(TypeError, match="Table reference"):
        CreateTableRequest(table="orders")
    with pytest.raises(TypeError, match="Table reference"):
        DropTableRequest(table="orders")
    with pytest.raises(TypeError, match="Table reference"):
        PartitionRequest.for_table_drop(PartitionStrategy.RANGE, table="orders")


def test_drop_preserves_the_supplied_namespaced_table_reference():
    dialect = DummyDialect()
    table = Table(dialect, "orders", catalog_name="catalog", schema_name="app")
    answer = dialect.suggest_drop_table(DropTableRequest(table=table))
    assert answer.statements[0].table is table
    assert answer.statements[0].table.catalog_name == "catalog"
    assert answer.statements[0].table.schema_name == "app"
