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


def _merge(dialect, *, matched=(), not_matched=(), by_source=()):
    source = ValuesExpression(
        dialect, [(Parameter(dialect, 1),)], "src", ["id"]
    )
    condition = ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "t"), Column(dialect, "id", "src")
    )
    return MergeStatement(
        dialect,
        target_table=Table(dialect, "t"),
        source=source,
        on_condition=condition,
        when_matched=list(matched),
        when_not_matched=list(not_matched),
        when_not_matched_by_source=list(by_source),
    )


def _action(dialect, action_type, **kwargs):
    return MergeAction(dialect, action_type=action_type, **kwargs)


def test_do_nothing_renders_in_every_branch_on_the_reference_dialect():
    dialect = DummyDialect()
    sql, params = _merge(
        dialect,
        matched=[_action(dialect, MergeActionType.DO_NOTHING)],
        not_matched=[_action(dialect, MergeActionType.DO_NOTHING)],
        by_source=[_action(dialect, MergeActionType.DO_NOTHING)],
    ).to_sql()

    assert "WHEN MATCHED THEN DO NOTHING" in sql
    assert "WHEN NOT MATCHED THEN DO NOTHING" in sql
    assert "WHEN NOT MATCHED BY SOURCE THEN DO NOTHING" in sql
    assert params == (1,)


def test_a_dialect_without_do_nothing_refuses_it_by_name():
    dialect = NoDoNothingDialect()
    with pytest.raises(UnsupportedFeatureError, match="no DO NOTHING action"):
        _merge(
            dialect,
            matched=[_action(dialect, MergeActionType.DO_NOTHING)],
        ).to_sql()


def test_a_dialect_without_by_source_refuses_the_branch():
    dialect = NoBySourceDialect()
    action = _action(dialect, MergeActionType.DELETE)
    with pytest.raises(UnsupportedFeatureError, match="no WHEN NOT MATCHED BY SOURCE"):
        _merge(dialect, by_source=[action]).to_sql()


def test_when_matched_refuses_an_insert_action():
    dialect = DummyDialect()
    action = _action(dialect, MergeActionType.INSERT, assignments={})
    with pytest.raises(UnsupportedFeatureError, match="WHEN MATCHED branch accepts only"):
        _merge(dialect, matched=[action]).to_sql()


def test_when_not_matched_refuses_an_update_action():
    dialect = DummyDialect()
    action = _action(
        dialect,
        MergeActionType.UPDATE,
        assignments={"name": Parameter(dialect, "x")},
    )
    with pytest.raises(UnsupportedFeatureError, match="WHEN NOT MATCHED branch accepts only"):
        _merge(dialect, not_matched=[action]).to_sql()


def test_when_not_matched_by_source_refuses_an_insert_action():
    dialect = DummyDialect()
    action = _action(
        dialect,
        MergeActionType.INSERT,
        assignments={"id": Parameter(dialect, 2)},
    )
    with pytest.raises(
        UnsupportedFeatureError, match="WHEN NOT MATCHED BY SOURCE branch accepts only"
    ):
        _merge(dialect, by_source=[action]).to_sql()


def test_delete_takes_no_assignments():
    dialect = DummyDialect()
    action = _action(
        dialect, MergeActionType.DELETE, assignments={"id": Parameter(dialect, 2)}
    )
    with pytest.raises(ValueError, match="DELETE action takes no assignments"):
        _merge(dialect, matched=[action]).to_sql()


def test_update_requires_an_assignment():
    dialect = DummyDialect()
    with pytest.raises(ValueError, match="UPDATE action requires at least one assignment"):
        _merge(dialect, matched=[_action(dialect, MergeActionType.UPDATE)]).to_sql()


def test_do_nothing_takes_no_assignments():
    dialect = DummyDialect()
    action = _action(
        dialect,
        MergeActionType.DO_NOTHING,
        assignments={"id": Parameter(dialect, 2)},
    )
    with pytest.raises(ValueError, match="DO NOTHING action takes no assignments"):
        _merge(dialect, matched=[action]).to_sql()


def test_an_action_needs_a_branch_context():
    dialect = DummyDialect()
    with pytest.raises(ValueError, match="needs its branch context"):
        dialect.format_merge_action(_action(dialect, MergeActionType.DELETE))


def test_the_branch_context_is_collected_at_construction():
    dialect = DummyDialect()
    action = _action(dialect, MergeActionType.DELETE)
    _merge(dialect, matched=[action]).to_sql()

    assert action.matched == "WHEN MATCHED"
