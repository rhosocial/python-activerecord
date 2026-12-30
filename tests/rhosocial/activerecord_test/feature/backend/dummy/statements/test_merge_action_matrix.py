# tests/rhosocial/activerecord_test/feature/backend/dummy/statements/test_merge_action_matrix.py
"""The MERGE branch/action matrix, checked once in the shared formatter.

Each branch accepts a fixed set of actions; asking for another one is refused
before any SQL is produced. The two optional facts -- DO NOTHING and the BY
SOURCE branch -- have their own switches, so a dialect that lacks them refuses
the request by name instead of spelling a statement its engine rejects.
"""

import pytest

from rhosocial.activerecord.backend.dialect import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    MergeAction,
    MergeActionType,
    MergeStatement,
    Parameter,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.sources.query_sources import (
    ValuesExpression,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class NoDoNothingDialect(DummyDialect):
    def supports_merge_do_nothing(self) -> bool:
        return False


class NoBySourceDialect(DummyDialect):
    def supports_merge_when_not_matched_by_source(self) -> bool:
        return False


def test_do_nothing_renders_in_every_branch_on_the_reference_dialect():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[MergeAction(dialect, action_type=MergeActionType.DO_NOTHING)],
        when_not_matched=[MergeAction(dialect, action_type=MergeActionType.DO_NOTHING)],
        when_not_matched_by_source=[
            MergeAction(dialect, action_type=MergeActionType.DO_NOTHING)
        ],
    )
    sql, params = statement.to_sql()

    assert "WHEN MATCHED THEN DO NOTHING" in sql
    assert "WHEN NOT MATCHED THEN DO NOTHING" in sql
    assert "WHEN NOT MATCHED BY SOURCE THEN DO NOTHING" in sql
    assert params == (1,)


def test_a_dialect_without_do_nothing_refuses_it_by_name():
    dialect = NoDoNothingDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[MergeAction(dialect, action_type=MergeActionType.DO_NOTHING)],
    )

    with pytest.raises(UnsupportedFeatureError, match="no DO NOTHING action"):
        statement.to_sql()


def test_a_dialect_without_by_source_refuses_the_branch():
    dialect = NoBySourceDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_not_matched_by_source=[
            MergeAction(dialect, action_type=MergeActionType.DELETE)
        ],
    )

    with pytest.raises(UnsupportedFeatureError, match="no WHEN NOT MATCHED BY SOURCE"):
        statement.to_sql()


def test_when_matched_refuses_an_insert_action():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[MergeAction(dialect, action_type=MergeActionType.INSERT)],
    )

    with pytest.raises(UnsupportedFeatureError, match="WHEN MATCHED branch accepts only"):
        statement.to_sql()


def test_when_not_matched_refuses_an_update_action():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_not_matched=[
            MergeAction(
                dialect,
                action_type=MergeActionType.UPDATE,
                assignments={"name": Parameter(dialect, "x")},
            )
        ],
    )

    with pytest.raises(UnsupportedFeatureError, match="WHEN NOT MATCHED branch accepts only"):
        statement.to_sql()


def test_when_not_matched_by_source_refuses_an_insert_action():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_not_matched_by_source=[
            MergeAction(
                dialect,
                action_type=MergeActionType.INSERT,
                assignments={"id": Parameter(dialect, 2)},
            )
        ],
    )

    with pytest.raises(
        UnsupportedFeatureError, match="WHEN NOT MATCHED BY SOURCE branch accepts only"
    ):
        statement.to_sql()


def test_delete_takes_no_assignments():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[
            MergeAction(
                dialect,
                action_type=MergeActionType.DELETE,
                assignments={"id": Parameter(dialect, 2)},
            )
        ],
    )

    with pytest.raises(ValueError, match="DELETE action takes no assignments"):
        statement.to_sql()


def test_update_requires_an_assignment():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[MergeAction(dialect, action_type=MergeActionType.UPDATE)],
    )

    with pytest.raises(ValueError, match="UPDATE action requires at least one assignment"):
        statement.to_sql()


def test_do_nothing_takes_no_assignments():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[
            MergeAction(
                dialect,
                action_type=MergeActionType.DO_NOTHING,
                assignments={"id": Parameter(dialect, 2)},
            )
        ],
    )

    with pytest.raises(ValueError, match="DO NOTHING action takes no assignments"):
        statement.to_sql()


def test_an_action_needs_a_branch_context():
    dialect = DummyDialect()

    with pytest.raises(ValueError, match="needs its branch context"):
        dialect.format_merge_action(
            MergeAction(dialect, action_type=MergeActionType.DELETE)
        )


def test_the_branch_context_is_collected_at_construction():
    dialect = DummyDialect()
    source = ValuesExpression(dialect, [(Parameter(dialect, 1),)], "src", ["id"])
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    action = MergeAction(dialect, action_type=MergeActionType.DELETE)
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=[action],
    )
    statement.to_sql()

    assert action.matched == "WHEN MATCHED"
