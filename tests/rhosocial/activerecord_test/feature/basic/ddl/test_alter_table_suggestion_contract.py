# tests/rhosocial/activerecord_test/feature/basic/ddl/test_alter_table_suggestion_contract.py
"""The ALTER TABLE request/answer contract: objects, shapes and invariants.

Offline only.  The contract is dialect-neutral, so a DummyDialect is enough to
build the ``Table`` reference; nothing here renders SQL or needs a server.
"""

import pytest

from rhosocial.activerecord.backend.cli.info import suggestion_category
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    IndexDefinition,
)
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    AlterStep,
    AlterStepRole,
    AlterTableProperty,
    AlterTableRequest,
    AlterTableSuggestion,
    ChangePointFallback,
    ColumnChangeShape,
    CommentChangeShape,
    CommentTarget,
    ConstraintChangeShape,
    ConstraintKind,
    CreateTableRequest,
    DataMovePlan,
    DataMoveRole,
    DataMoveStep,
    FailurePolicy,
    IndexChangeShape,
    SequenceChangeShape,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableAdvisory,
    TableObjectKind,
    TableObjectOperation,
    TableOptionsChangeShape,
    TableRebuildPlan,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    AlterTableSuggestionSupport,
)


def _table():
    return Table(DummyDialect(), "demo")


def test_request_accepts_the_table_object_graph_and_normalises_properties():
    request = AlterTableRequest(
        table=_table(),
        columns=(
            ColumnChangeShape(
                "name", TableObjectOperation.ALTER, new_declaration="varchar"
            ),
        ),
        indexes=(IndexChangeShape("idx_name", TableObjectOperation.CREATE),),
        constraints=(
            ConstraintChangeShape(
                ConstraintKind.UNIQUE,
                TableObjectOperation.CREATE,
                name="uq_name",
                columns=("name",),
            ),
        ),
        comments=(
            CommentChangeShape(
                CommentTarget.TABLE,
                TableObjectOperation.ALTER,
                old_text="old",
                new_text="new",
            ),
        ),
        sequences=(SequenceChangeShape(TableObjectOperation.CREATE, name="demo_seq"),),
        table_options=TableOptionsChangeShape(changed=("engine",)),
        requested=(AlterTableProperty.COLUMNS, AlterTableProperty.INDEXES),
    )
    assert request.has_changes
    assert request.requested == (AlterTableProperty.COLUMNS, AlterTableProperty.INDEXES)


def test_request_rejects_a_bare_name_and_an_empty_change_set():
    with pytest.raises(TypeError):
        AlterTableRequest(
            table="demo",
            columns=(ColumnChangeShape("name", TableObjectOperation.ALTER),),
        )
    with pytest.raises(ValueError):
        AlterTableRequest(table=_table())
    with pytest.raises(TypeError):
        AlterTableRequest(table=_table(), requested=("not_a_property",))


def test_column_rename_requires_a_target_name():
    with pytest.raises(ValueError):
        ColumnChangeShape("old", TableObjectOperation.RENAME)


def test_comment_clear_and_new_text_are_exclusive():
    with pytest.raises(ValueError):
        CommentChangeShape(
            CommentTarget.COLUMN,
            TableObjectOperation.ALTER,
            column="name",
            new_text="text",
            clear=True,
        )
    with pytest.raises(ValueError):
        CommentChangeShape(CommentTarget.COLUMN, TableObjectOperation.ALTER)


def test_sequence_drop_requires_a_name():
    with pytest.raises(ValueError):
        SequenceChangeShape(TableObjectOperation.DROP)


def test_absorbed_answer_is_not_executable_by_itself():
    answer = AlterTableSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.ABSORBED,
        steps=(
            AlterStep(AlterStepRole.DROP_INDEX, target="idx_name"),
            AlterStep(AlterStepRole.DROP_COLUMN, target="name"),
        ),
        ordered=True,
        failure_policy=FailurePolicy.STOP_AND_REPORT,
        advisories=(TableAdvisory.NON_TRANSACTIONAL_CHAIN,),
    )
    assert not answer.is_actionable
    assert answer.plan_or_none() is None
    assert answer.step_roles == (
        AlterStepRole.DROP_INDEX,
        AlterStepRole.DROP_COLUMN,
    )


def test_absorbed_answer_must_not_carry_a_statement_chain():
    with pytest.raises(ValueError):
        AlterTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSORBED,
            statements=(object(),),
        )


def test_valued_answer_must_carry_statements():
    with pytest.raises(ValueError):
        AlterTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            steps=(AlterStep(AlterStepRole.ADD_COLUMN),),
        )


def test_refusal_is_absent_and_names_an_alternative_and_a_reason():
    with pytest.raises(ValueError):
        AlterTableSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=(ChangePointFallback.REBUILD,),
        )
    answer = AlterTableSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        alternatives=(ChangePointFallback.REBUILD,),
        reason="SQLite cannot change a column type in place",
    )
    assert not answer.is_actionable
    assert answer.alternatives == (ChangePointFallback.REBUILD,)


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


def test_the_protocol_is_structural_and_runtime_checkable():
    class Dialect:
        def suggest_alter_table(self, request):  # pragma: no cover - shape only
            raise NotImplementedError

    assert isinstance(Dialect(), AlterTableSuggestionSupport)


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
        inherits=("parent",),
    )
    from rhosocial.activerecord.backend.suggestion import supplied_properties

    supplied = supplied_properties(request)
    assert "if_not_exists" in supplied
    assert "table_options" in supplied
    assert "storage" in supplied
    assert "tablespace" in supplied
    assert "inherits" in supplied


def test_column_change_carries_the_data_flags():
    changed = ColumnChangeShape("age", TableObjectOperation.ALTER, data_change=True)
    assert changed.data_change
    added = ColumnChangeShape("code", TableObjectOperation.CREATE, needs_backfill=True)
    assert added.needs_backfill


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


def test_alter_answer_without_the_required_data_is_incomplete():
    answer = AlterTableSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        steps=(AlterStep(AlterStepRole.ADD_COLUMN, target="code"),),
        statements=(object(),),
        requires_data=True,
    )
    assert answer.is_actionable
    assert answer.missing_data
    assert not answer.is_complete

    complete = AlterTableSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        steps=(AlterStep(AlterStepRole.ADD_COLUMN, target="code"),),
        statements=(object(),),
        requires_data=True,
        data=DataMovePlan(steps=(DataMoveStep(DataMoveRole.BACKFILL),)),
    )
    assert complete.is_complete


def test_alter_answer_rejects_an_empty_data_plan():
    with pytest.raises(ValueError):
        AlterTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            steps=(AlterStep(AlterStepRole.ADD_COLUMN, target="code"),),
            statements=(object(),),
            data=DataMovePlan(),
        )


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


def test_dummy_alter_reference_plan_orders_the_object_graph():
    request = AlterTableRequest(
        table=_table(),
        columns=(
            ColumnChangeShape("legacy", TableObjectOperation.DROP),
            ColumnChangeShape("age", TableObjectOperation.ALTER),
            ColumnChangeShape("code", TableObjectOperation.CREATE, needs_backfill=True),
        ),
        indexes=(
            IndexChangeShape("idx_code", TableObjectOperation.CREATE),
            IndexChangeShape("idx_name", TableObjectOperation.DROP),
        ),
        constraints=(
            ConstraintChangeShape(
                ConstraintKind.UNIQUE,
                TableObjectOperation.CREATE,
                name="uq_code",
                columns=("code",),
            ),
        ),
        comments=(
            CommentChangeShape(
                CommentTarget.TABLE,
                TableObjectOperation.ALTER,
                new_text="demo",
            ),
        ),
        table_options=TableOptionsChangeShape(changed=("engine",)),
        rename="demo_v2",
        requested=(
            AlterTableProperty.COLUMNS,
            AlterTableProperty.INDEXES,
            AlterTableProperty.COMMENTS,
        ),
    )
    answer = DummyDialect().suggest_alter_table(request)
    assert isinstance(DummyDialect(), AlterTableSuggestionSupport)
    assert answer.state is SuggestionValueState.ABSORBED
    assert answer.ordered
    roles = answer.step_roles
    assert roles.index(AlterStepRole.DROP_COLUMN) < roles.index(
        AlterStepRole.ADD_COLUMN
    )
    assert roles.index(AlterStepRole.ADD_COLUMN) < roles.index(AlterStepRole.ADD_INDEX)
    assert roles[-1] is AlterStepRole.RENAME_TABLE
    assert answer.requires_data
    assert not answer.is_complete
    assert answer.reports_cover(request.requested)


def test_sqlite_alter_plan_orders_the_in_place_actions():
    dialect = SQLiteDialect()
    request = AlterTableRequest(
        table=_table(),
        columns=(
            ColumnChangeShape("old_name", TableObjectOperation.RENAME, new_name="name"),
            ColumnChangeShape(
                "code",
                TableObjectOperation.CREATE,
                new_declaration=ColumnDefinition(
                    dialect, "code", IntegerType(dialect)
                ),
            ),
        ),
        indexes=(
            IndexChangeShape(
                "idx_code",
                TableObjectOperation.CREATE,
                declaration=IndexDefinition(
                    dialect, name="idx_code", columns=["code"]
                ),
            ),
        ),
        rename="demo_v2",
    )
    answer = dialect.suggest_alter_table(request)
    assert answer.state is SuggestionValueState.VALUED
    assert len(answer.statements) == 4
    assert answer.ordered
    assert answer.step_roles == (
        AlterStepRole.RENAME_COLUMN,
        AlterStepRole.ADD_COLUMN,
        AlterStepRole.ADD_INDEX,
        AlterStepRole.RENAME_TABLE,
    )
    assert answer.failure_policy is FailurePolicy.ATOMIC
    assert not answer.requires_data


def test_sqlite_alter_plan_refuses_a_type_change_with_the_rebuild_route():
    request = AlterTableRequest(
        table=_table(),
        columns=(
            ColumnChangeShape(
                "amount",
                TableObjectOperation.ALTER,
                old_declaration="INTEGER",
                new_declaration="REAL",
                data_change=True,
            ),
        ),
    )
    answer = SQLiteDialect().suggest_alter_table(request)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert ChangePointFallback.REBUILD in answer.alternatives
    assert answer.rebuild is not None
    assert answer.rebuild.data is not None and answer.rebuild.data.is_actionable
    assert answer.requires_data
    assert not answer.is_complete


def test_sqlite_alter_plan_refuses_comments_with_the_migration_route():
    request = AlterTableRequest(
        table=_table(),
        comments=(
            CommentChangeShape(
                CommentTarget.TABLE,
                TableObjectOperation.ALTER,
                new_text="demo",
            ),
        ),
    )
    answer = SQLiteDialect().suggest_alter_table(request)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert ChangePointFallback.MIGRATION in answer.alternatives
    assert answer.rebuild is None
    assert not answer.requires_data


def test_table_lifecycle_family_names_create_drop_alter_and_reshape():
    for protocol in (
        "CreateTableSuggestionSupport",
        "DropTableSuggestionSupport",
        "AlterTableSuggestionSupport",
        "TableReshapeSuggestionSupport",
        "TableSwapSuggestionSupport",
        "DataCopySuggestionSupport",
    ):
        assert suggestion_category(protocol) == "Table lifecycle"
