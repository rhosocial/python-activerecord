# tests/rhosocial/activerecord_test/feature/basic/ddl/test_alter_table_suggestion_contract.py
"""The shared ALTER TABLE plan vocabulary: rebuild and data-move values.

Offline only.  The contract is dialect-neutral, so a DummyDialect is enough to
build the ``Table`` reference; nothing here renders SQL or needs a server.
"""

import pytest

from rhosocial.activerecord.backend.cli.info import suggestion_category
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import (
    AlterStep,
    AlterStepRole,
    CreateTableRequest,
    DataMovePlan,
    DataMoveRole,
    DataMoveStep,
    TableObjectKind,
    TableRebuildPlan,
)


def _table():
    return Table(DummyDialect(), "demo")


def test_rebuild_plan_is_a_chain_that_can_be_applied():
    plan = TableRebuildPlan(
        steps=(AlterStep(AlterStepRole.REBUILD, target="demo_new"),),
        source="demo",
        target="demo_new",
        reason="the engine has no in-place type change",
    )
    assert plan.is_actionable
    assert plan.data_copy


def test_rebuild_plan_may_be_empty_when_the_dialect_has_not_named_the_chain():
    assert not TableRebuildPlan().is_actionable


def test_table_object_kinds_cover_the_create_request_graph():
    assert {str(kind) for kind in TableObjectKind} == {
        "table",
        "column",
        "primary_key",
        "index",
        "constraint",
        "comment",
        "sequence",
        "partition",
        "table_options",
    }


def test_create_request_carries_table_options_and_reports_them():
    request = CreateTableRequest(
        table=_table(),
        if_not_exists=True,
        table_options=object(),
        storage=object(),
        tablespace="ts_demo",
        inherits=(Table(_table().dialect, "parent"),),
    )
    from rhosocial.activerecord.backend.suggestion import supplied_properties

    supplied = supplied_properties(request)
    assert "if_not_exists" in supplied
    assert "table_options" in supplied
    assert "storage" in supplied
    assert "tablespace" in supplied
    assert "inherits" in supplied


def test_data_plan_is_actionable_only_with_a_step():
    assert not DataMovePlan().is_actionable
    step = DataMoveStep(DataMoveRole.COPY, target="demo_new")
    plan = DataMovePlan(
        steps=(step,), idempotent=True, restartable=True, batch_limit=1000
    )
    assert plan.is_actionable
    with pytest.raises(ValueError):
        DataMoveStep(DataMoveRole.COPY, batch_size=0)
    with pytest.raises(ValueError):
        DataMovePlan(steps=(step,), batch_limit=0)


def test_rebuild_without_a_copy_plan_is_not_complete():
    rebuild = TableRebuildPlan(
        steps=(AlterStep(AlterStepRole.REBUILD, target="demo_new"),),
        data_copy=True,
    )
    assert rebuild.is_actionable
    assert not rebuild.is_complete

    with_copy = TableRebuildPlan(
        steps=(AlterStep(AlterStepRole.REBUILD, target="demo_new"),),
        data=DataMovePlan(steps=(DataMoveStep(DataMoveRole.COPY),)),
    )
    assert with_copy.is_complete


def test_table_lifecycle_family_names_create_drop_alter_and_reshape():
    for protocol in (
        "CreateTableSuggestionSupport",
        "DropTableSuggestionSupport",
        "AlterAddColumnSuggestionSupport",
        "TableReshapeSuggestionSupport",
        "TableSwapSuggestionSupport",
        "DataCopySuggestionSupport",
    ):
        assert suggestion_category(protocol) == "Table lifecycle"
