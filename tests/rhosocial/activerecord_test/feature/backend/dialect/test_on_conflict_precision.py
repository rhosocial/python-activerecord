# tests/rhosocial/activerecord_test/feature/backend/dialect/test_on_conflict_precision.py
"""Per-part ON CONFLICT switches and their validators.

The conflict clause is one form carrying five independent facts (a named
target, DO NOTHING, DO UPDATE, a WHERE on the update branch, and multiple
clauses). A dialect that cannot express one of them now says so, and formatting
refuses instead of dropping that part or spelling a statement the engine cannot
run.
"""

import pytest

from rhosocial.activerecord.backend.dialect import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    InsertStatement,
    OnConflictClause,
    Parameter,
    ProposedValue,
    ValuesSource,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class NoTargetDialect(DummyDialect):
    """The clause fires on any unique violation and cannot name one."""

    def supports_on_conflict_target(self) -> bool:
        return False


class NoDoNothingDialect(DummyDialect):
    """DO NOTHING is not expressible by this clause form."""

    def supports_on_conflict_do_nothing(self) -> bool:
        return False


class NoDoUpdateDialect(DummyDialect):
    """DO UPDATE cannot write the proposed value back."""

    def supports_on_conflict_do_update(self) -> bool:
        return False


class NoUpdateWhereDialect(DummyDialect):
    """The update branch has no WHERE."""

    def supports_on_conflict_update_where(self) -> bool:
        return False


class NoTargetWhereDialect(DummyDialect):
    """The clause cannot name a partial index's predicate."""

    def supports_on_conflict_target_where(self) -> bool:
        return False


class NoConstraintDialect(DummyDialect):
    """The clause cannot name a unique constraint."""

    def supports_on_conflict_constraint(self) -> bool:
        return False


class NoUpsertDialect(DummyDialect):
    """The coarse gate is closed even though the clause switches are open."""

    def supports_upsert(self) -> bool:
        return False


def test_the_reference_dialect_answers_every_part():
    dialect = DummyDialect()
    for name in (
        "supports_on_conflict_clause",
        "supports_on_conflict_target",
        "supports_on_conflict_do_nothing",
        "supports_on_conflict_do_update",
        "supports_on_conflict_update_where",
        "supports_on_conflict_target_where",
        "supports_on_conflict_constraint",
        "supports_multiple_on_conflict_clauses",
    ):
        assert getattr(dialect, name)() is True, name


def test_a_named_target_is_rendered_when_supported():
    dialect = DummyDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(dialect, ["a"], do_nothing=True),
    )
    sql, params = statement.to_sql()

    assert "ON CONFLICT" in sql
    assert "a" in sql
    assert "DO NOTHING" in sql
    assert params == (1,)


def test_a_dialect_without_target_support_refuses_a_named_target():
    dialect = NoTargetDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(dialect, ["a"], do_nothing=True),
    )

    with pytest.raises(UnsupportedFeatureError, match="cannot name the uniqueness"):
        statement.to_sql()


def test_a_dialect_without_target_support_still_spells_an_unscoped_clause():
    dialect = NoTargetDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(dialect, None, do_nothing=True),
    )
    sql, _ = statement.to_sql()

    assert "ON CONFLICT DO NOTHING" in sql


def test_do_nothing_is_refused_when_the_clause_cannot_express_it():
    dialect = NoDoNothingDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(dialect, ["a"], do_nothing=True),
    )

    with pytest.raises(UnsupportedFeatureError, match="no DO NOTHING clause"):
        statement.to_sql()


def test_do_update_is_refused_when_the_clause_cannot_write_back():
    dialect = NoDoUpdateDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            update_assignments={"b": Parameter(dialect, 2)},
        ),
    )

    with pytest.raises(UnsupportedFeatureError, match="cannot write the proposed row"):
        statement.to_sql()


def test_the_proposed_value_is_the_excluded_pseudo_relation():
    dialect = DummyDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            update_assignments={"b": ProposedValue(dialect, "b")},
        ),
    )
    sql, _ = statement.to_sql()

    assert 'DO UPDATE SET "b" = excluded."b"' in sql


def test_update_where_is_refused_when_the_branch_has_no_where():
    dialect = NoUpdateWhereDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            update_assignments={"b": Parameter(dialect, 2)},
            update_where=ComparisonPredicate(
                dialect, "=", Column(dialect, "b"), Parameter(dialect, 1)
            ),
        ),
    )

    with pytest.raises(UnsupportedFeatureError, match="no WHERE on the update branch"):
        statement.to_sql()


def test_an_unscoped_update_is_spelled_when_the_grammar_allows_it():
    dialect = DummyDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            update_assignments={"b": Parameter(dialect, 2)},
            update_where=ComparisonPredicate(
                dialect, "=", Column(dialect, "b"), Parameter(dialect, 1)
            ),
        ),
    )
    sql, _ = statement.to_sql()

    assert "DO UPDATE SET" in sql
    assert "WHERE" in sql


def test_the_gate_is_checked_before_the_parts():
    dialect = NoUpsertDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(dialect, ["a"], do_nothing=True),
    )

    with pytest.raises(UnsupportedFeatureError, match="UPSERT"):
        statement.to_sql()


def test_validators_pass_when_the_part_is_absent():
    no_target = NoTargetDialect()
    clause = OnConflictClause(no_target, None, do_nothing=True)
    assert no_target.validate_on_conflict_target(clause) is True

    no_nothing = NoDoNothingDialect()
    clause = OnConflictClause(
        no_nothing, ["a"], update_assignments={"b": Parameter(no_nothing, 2)}
    )
    assert no_nothing.validate_on_conflict_do_nothing(clause) is True

    no_update = NoDoUpdateDialect()
    clause = OnConflictClause(no_update, ["a"], do_nothing=True)
    assert no_update.validate_on_conflict_do_update(clause) is True

    no_where = NoUpdateWhereDialect()
    clause = OnConflictClause(
        no_where, ["a"], update_assignments={"b": Parameter(no_where, 2)}
    )
    assert no_where.validate_on_conflict_update_where(clause) is True


def test_a_target_predicate_is_spelled_after_the_target():
    dialect = DummyDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            do_nothing=True,
            conflict_target_where=ComparisonPredicate(
                dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
            ),
        ),
    )
    sql, params = statement.to_sql()

    assert "WHERE" in sql
    assert sql.index("WHERE") < sql.index("DO NOTHING")
    assert params == (1, 0)


def test_a_target_predicate_is_refused_when_not_inferable():
    dialect = NoTargetWhereDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["a"],
            do_nothing=True,
            conflict_target_where=ComparisonPredicate(
                dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
            ),
        ),
    )

    with pytest.raises(UnsupportedFeatureError, match="partial unique index"):
        statement.to_sql()


def test_a_named_constraint_is_spelled_instead_of_a_target():
    dialect = DummyDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect, None, do_nothing=True, conflict_constraint="ux_a"
        ),
    )
    sql, _ = statement.to_sql()

    assert "ON CONSTRAINT" in sql
    assert "DO NOTHING" in sql


def test_a_named_constraint_is_refused_when_not_spellable():
    dialect = NoConstraintDialect()
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "t"),
        source=source,
        on_conflict=OnConflictClause(
            dialect, None, do_nothing=True, conflict_constraint="ux_a"
        ),
    )

    with pytest.raises(UnsupportedFeatureError, match="cannot name a constraint"):
        statement.to_sql()


def test_a_constraint_and_a_target_are_alternatives():
    dialect = DummyDialect()
    with pytest.raises(ValueError):
        OnConflictClause(
            dialect, ["a"], do_nothing=True, conflict_constraint="ux_a"
        )


def test_a_target_predicate_needs_a_target():
    dialect = DummyDialect()
    with pytest.raises(ValueError):
        OnConflictClause(
            dialect,
            None,
            do_nothing=True,
            conflict_target_where=ComparisonPredicate(
                dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
            ),
        )
