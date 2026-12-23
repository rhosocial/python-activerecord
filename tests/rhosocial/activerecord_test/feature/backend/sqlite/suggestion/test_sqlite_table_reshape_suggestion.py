# tests/rhosocial/activerecord_test/feature/backend/sqlite/suggestion/test_sqlite_table_reshape_suggestion.py
"""SQLite's reshape, swap and copy answers, rendered offline."""

import pytest

from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    Parameter,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    ChangePointFallback,
    DataCopyRequest,
    DataCopyRoute,
    ReshapeMode,
    ReshapeRoute,
    ReshapeStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    SwapStrategy,
    TableReshapeRequest,
    TableSwapRequest,
)


def _dialect():
    return SQLiteDialect()


def _table(dialect, name):
    return Table(dialect, name)


def _declaration(dialect, name):
    return CreateTableStatement(
        dialect,
        _table(dialect, name),
        (
            ColumnDefinition(
                dialect,
                "id",
                IntegerType(dialect),
                constraints=[
                    ColumnConstraint(
                        dialect,
                        branch=ColumnPrimaryKeyConstraint(dialect),
                    )
                ],
            ),
            ColumnDefinition(dialect, "code", TextType(dialect)),
        ),
    )


def _reshape(dialect, mode=ReshapeMode.RESHAPE, rules=("left", "right")):
    source = _table(dialect, "t")
    if mode is ReshapeMode.SPLIT:
        targets = (_table(dialect, "ta"), _table(dialect, "tb"))
        declarations = (
            _declaration(dialect, "ta__staging"),
            _declaration(dialect, "tb__staging"),
        )
        return TableReshapeRequest(
            mode,
            (source,),
            targets,
            target_declarations=declarations,
            staging_names=("ta__staging", "tb__staging"),
            backup_names=("t__backup",),
            split_rules=rules,
        )
    if mode is ReshapeMode.MERGE:
        sources = (_table(dialect, "ta"), _table(dialect, "tb"))
        target = _table(dialect, "t")
        return TableReshapeRequest(
            mode,
            sources,
            (target,),
            target_declarations=(_declaration(dialect, "t__staging"),),
            staging_names=("t__staging",),
            backup_names=("ta__backup", "tb__backup"),
            merge_rules=rules,
        )
    return TableReshapeRequest(
        mode,
        (source,),
        (_table(dialect, "t"),),
        target_declarations=(_declaration(dialect, "t__staging"),),
        staging_names=("t__staging",),
        backup_names=("t__backup",),
    )


def _sql(statements):
    return [statement.to_sql()[0] for statement in statements]


def test_shadow_reshape_creates_copies_and_swaps_transactionally():
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(_reshape(dialect))

    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.VALUED
    assert answer.route is ReshapeRoute.SHADOW
    assert answer.is_actionable
    assert len(answer.swaps) == 1
    assert len(answer.copies) == 1
    assert answer.swaps[0].strategy is SwapStrategy.TRANSACTIONAL_RENAMES
    assert answer.swaps[0].atomic is True
    assert answer.requires_quiesce is True
    assert answer.requires_data is True
    assert _sql(answer.statements) == [
        'CREATE TABLE "t__staging" ("id" INTEGER PRIMARY KEY, "code" TEXT)',
        'ALTER TABLE "t" RENAME TO "t__backup"',
        'ALTER TABLE "t__staging" RENAME TO "t"',
    ]
    assert _sql(answer.rollback_statements) == [
        'ALTER TABLE "t" RENAME TO "t__staging"',
        'ALTER TABLE "t__backup" RENAME TO "t"',
    ]
    for step in answer.steps:
        assert step.statement is not None


def test_split_answer_has_one_swap_and_copy_per_target():
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(_reshape(dialect, ReshapeMode.SPLIT))

    assert answer.route is ReshapeRoute.SPLIT_MERGE
    assert len(answer.swaps) == 2
    assert len(answer.copies) == 2
    assert len(answer.steps) == 5
    assert _sql(answer.statements)[-3:] == [
        'ALTER TABLE "t" RENAME TO "t__backup"',
        'ALTER TABLE "ta__staging" RENAME TO "ta"',
        'ALTER TABLE "tb__staging" RENAME TO "tb"',
    ]


def test_merge_answer_has_one_copy_per_source_and_one_swap():
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(_reshape(dialect, ReshapeMode.MERGE))

    assert answer.route is ReshapeRoute.SPLIT_MERGE
    assert len(answer.swaps) == 1
    assert len(answer.copies) == 2
    assert _sql(answer.statements)[-3:] == [
        'ALTER TABLE "ta" RENAME TO "ta__backup"',
        'ALTER TABLE "tb" RENAME TO "tb__backup"',
        'ALTER TABLE "t__staging" RENAME TO "t"',
    ]


def _rule(dialect, value):
    return ComparisonPredicate(
        dialect, "=", Column(dialect, "region"), Parameter(dialect, value)
    )


def test_split_copies_carry_each_branch_rule_as_its_source_filter():
    dialect = _dialect()
    left, right = _rule(dialect, "left"), _rule(dialect, "right")
    answer = dialect.suggest_table_reshape(
        _reshape(dialect, ReshapeMode.SPLIT, rules=(left, right))
    )

    assert [copy.source_filter for copy in answer.copies] == [left, right]
    assert answer.copies[0].source_filter.to_sql() == ('"region" = ?', ("left",))


def test_merge_copies_carry_each_source_rule_as_its_source_filter():
    dialect = _dialect()
    first, second = _rule(dialect, "a"), _rule(dialect, "b")
    answer = dialect.suggest_table_reshape(
        _reshape(dialect, ReshapeMode.MERGE, rules=(first, second))
    )

    assert [copy.source_filter for copy in answer.copies] == [first, second]


def test_opaque_rules_leave_the_source_filter_unset():
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(_reshape(dialect, ReshapeMode.SPLIT))

    assert all(copy.source_filter is None for copy in answer.copies)


def test_swap_replaces_an_existing_table():
    dialect = _dialect()
    answer = dialect.suggest_table_swap(
        TableSwapRequest(
            staging_name="t__staging",
            table=_table(dialect, "t"),
            backup_name="t__backup",
        )
    )
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.strategy is SwapStrategy.TRANSACTIONAL_RENAMES
    assert _sql(answer.statements) == [
        'ALTER TABLE "t" RENAME TO "t__backup"',
        'ALTER TABLE "t__staging" RENAME TO "t"',
    ]


def test_swap_names_a_new_target_table_without_a_backup():
    dialect = _dialect()
    answer = dialect.suggest_table_swap(
        TableSwapRequest(staging_name="branch__staging", final_name="branch")
    )
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.strategy is SwapStrategy.TRANSACTIONAL_RENAMES
    assert _sql(answer.statements) == ['ALTER TABLE "branch__staging" RENAME TO "branch"']
    assert _sql(answer.rollback_statements) == ['ALTER TABLE "branch" RENAME TO "branch__staging"']


def test_copy_names_its_chunk_key_and_batch_route():
    dialect = _dialect()
    answer = dialect.suggest_data_copy(
        DataCopyRequest(
            source=_table(dialect, "t"),
            target=_table(dialect, "t__staging"),
            columns=(("id", "id"), ("code", "code")),
            chunk_key=("id",),
            batch_size=250,
        )
    )
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.route is DataCopyRoute.INSERT_SELECT
    assert answer.chunk_key == ("id",)
    assert answer.batch_limit == 250
    assert answer.copy_statements == ()
    assert answer.is_actionable


def test_online_copy_and_native_reshape_are_refused_explicitly():
    dialect = _dialect()
    native = dialect.suggest_table_reshape(
        TableReshapeRequest(
            ReshapeMode.RESHAPE,
            (_table(dialect, "t"),),
            (_table(dialect, "t"),),
            strategy=ReshapeStrategy.NATIVE,
        )
    )
    assert native.status is SuggestionAnswerStatus.REFUSED
    assert native.state is SuggestionValueState.ABSENT
    assert ChangePointFallback.REBUILD in native.alternatives

    online = dialect.suggest_table_reshape(
        TableReshapeRequest(
            ReshapeMode.RESHAPE,
            (_table(dialect, "t"),),
            (_table(dialect, "t"),),
            online=True,
        )
    )
    assert online.status is SuggestionAnswerStatus.REFUSED
    assert online.state is SuggestionValueState.ABSENT
    assert ChangePointFallback.AUTHORISED_PLAN in online.alternatives

    copy = dialect.suggest_data_copy(
        DataCopyRequest(
            source=_table(dialect, "t"),
            target=_table(dialect, "t__staging"),
            chunk_key=("id",),
            online=True,
        )
    )
    assert copy.status is SuggestionAnswerStatus.REFUSED
    assert copy.alternatives


def test_reshape_needs_a_declaration_and_a_primary_key():
    dialect = _dialect()
    missing = dialect.suggest_table_reshape(
        TableReshapeRequest(
            ReshapeMode.RESHAPE,
            (_table(dialect, "t"),),
            (_table(dialect, "t"),),
            staging_names=("t__staging",),
            backup_names=("t__backup",),
        )
    )
    assert missing.status is SuggestionAnswerStatus.REFUSED
    assert ChangePointFallback.SUPPLY_DECLARATION in missing.alternatives

    no_key = CreateTableStatement(
        dialect,
        _table(dialect, "t__staging"),
        (ColumnDefinition(dialect, "code", TextType(dialect)),),
    )
    answer = dialect.suggest_table_reshape(
        TableReshapeRequest(
            ReshapeMode.RESHAPE,
            (_table(dialect, "t"),),
            (_table(dialect, "t"),),
            target_declarations=(no_key,),
            staging_names=("t__staging",),
            backup_names=("t__backup",),
        )
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert "chunk key" in answer.reason


def test_dependents_block_the_reshape():
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(
        TableReshapeRequest(
            ReshapeMode.RESHAPE,
            (_table(dialect, "t"),),
            (_table(dialect, "t"),),
            target_declarations=(_declaration(dialect, "t__staging"),),
            staging_names=("t__staging",),
            backup_names=("t__backup",),
            dependents=("view v_t",),
        )
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.dependents_policy.value == "block"


@pytest.mark.parametrize("mode", [ReshapeMode.RESHAPE, ReshapeMode.SPLIT, ReshapeMode.MERGE])
def test_every_valued_reshape_step_carries_its_statement(mode):
    dialect = _dialect()
    answer = dialect.suggest_table_reshape(_reshape(dialect, mode))
    assert answer.is_actionable
    assert answer.steps
    for step in answer.steps:
        assert step.statement is not None
