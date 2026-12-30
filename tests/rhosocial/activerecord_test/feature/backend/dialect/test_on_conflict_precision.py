# tests/rhosocial/activerecord_test/feature/backend/dialect/test_on_conflict_precision.py
"""Per-part ON CONFLICT switches and their validators.

The conflict clause is one form carrying five independent facts (a named
target, DO NOTHING, DO UPDATE, a WHERE on the update branch, and multiple
clauses). A dialect that cannot express one of them now says so, and rendering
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


def _insert(dialect, clause):
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]])
    return InsertStatement(dialect, into=Table(dialect, "t"), source=source, on_conflict=clause)


def _update_clause(dialect, *, guarded: bool):
    where = None
    if guarded:
        where = ComparisonPredicate(dialect, "=", Column(dialect, "b"), Parameter(dialect, 1))
    return OnConflictClause(
        dialect,
        ["a"],
        update_assignments={"b": Parameter(dialect, 2)},
        update_where=where,
    )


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
    sql, params = _insert(dialect, OnConflictClause(dialect, ["a"], do_nothing=True)).to_sql()

    assert "ON CONFLICT" in sql
    assert "a" in sql
    assert "DO NOTHING" in sql
    assert params == (1,)


def test_a_dialect_without_target_support_refuses_a_named_target():
    dialect = NoTargetDialect()
    with pytest.raises(UnsupportedFeatureError, match="cannot name the uniqueness"):
        _insert(dialect, OnConflictClause(dialect, ["a"], do_nothing=True)).to_sql()


def test_a_dialect_without_target_support_still_renders_an_unscoped_clause():
    dialect = NoTargetDialect()
    sql, _ = _insert(dialect, OnConflictClause(dialect, None, do_nothing=True)).to_sql()

    assert "ON CONFLICT DO NOTHING" in sql


def test_do_nothing_is_refused_when_the_clause_cannot_express_it():
    dialect = NoDoNothingDialect()
    with pytest.raises(UnsupportedFeatureError, match="no DO NOTHING clause"):
        _insert(dialect, OnConflictClause(dialect, ["a"], do_nothing=True)).to_sql()


def test_do_update_is_refused_when_the_clause_cannot_write_back():
    dialect = NoDoUpdateDialect()
    with pytest.raises(UnsupportedFeatureError, match="cannot write the proposed row"):
        _insert(dialect, _update_clause(dialect, guarded=False)).to_sql()


def test_the_proposed_value_is_the_excluded_pseudo_relation():
    dialect = DummyDialect()
    clause = OnConflictClause(
        dialect,
        ["a"],
        update_assignments={"b": ProposedValue(dialect, "b")},
    )
    sql, _ = _insert(dialect, clause).to_sql()

    assert 'DO UPDATE SET "b" = excluded."b"' in sql


def test_update_where_is_refused_when_the_branch_has_no_where():
    dialect = NoUpdateWhereDialect()
    with pytest.raises(UnsupportedFeatureError, match="no WHERE on the update branch"):
        _insert(dialect, _update_clause(dialect, guarded=True)).to_sql()


def test_an_unscoped_update_is_rendered_when_the_grammar_allows_it():
    dialect = DummyDialect()
    sql, _ = _insert(dialect, _update_clause(dialect, guarded=True)).to_sql()

    assert "DO UPDATE SET" in sql
    assert "WHERE" in sql


def test_the_gate_is_checked_before_the_parts():
    dialect = NoUpsertDialect()
    with pytest.raises(UnsupportedFeatureError, match="UPSERT"):
        _insert(dialect, OnConflictClause(dialect, ["a"], do_nothing=True)).to_sql()


def test_validators_pass_when_the_part_is_absent():
    no_target = NoTargetDialect()
    clause = OnConflictClause(no_target, None, do_nothing=True)
    assert no_target.validate_on_conflict_target(clause) is True

    no_nothing = NoDoNothingDialect()
    clause = _update_clause(no_nothing, guarded=False)
    assert no_nothing.validate_on_conflict_do_nothing(clause) is True

    no_update = NoDoUpdateDialect()
    clause = OnConflictClause(no_update, ["a"], do_nothing=True)
    assert no_update.validate_on_conflict_do_update(clause) is True

    no_where = NoUpdateWhereDialect()
    clause = _update_clause(no_where, guarded=False)
    assert no_where.validate_on_conflict_update_where(clause) is True


def test_a_target_predicate_is_rendered_after_the_target():
    dialect = DummyDialect()
    predicate = ComparisonPredicate(
        dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
    )
    clause = OnConflictClause(
        dialect, ["a"], do_nothing=True, conflict_target_where=predicate
    )
    sql, params = _insert(dialect, clause).to_sql()

    assert "WHERE" in sql
    assert sql.index("WHERE") < sql.index("DO NOTHING")
    assert params == (1, 0)


def test_a_target_predicate_is_refused_when_not_inferable():
    dialect = NoTargetWhereDialect()
    predicate = ComparisonPredicate(
        dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
    )
    with pytest.raises(UnsupportedFeatureError, match="partial unique index"):
        _insert(
            dialect,
            OnConflictClause(
                dialect, ["a"], do_nothing=True, conflict_target_where=predicate
            ),
        ).to_sql()


def test_a_named_constraint_is_rendered_instead_of_a_target():
    dialect = DummyDialect()
    clause = OnConflictClause(
        dialect, None, do_nothing=True, conflict_constraint="ux_a"
    )
    sql, _ = _insert(dialect, clause).to_sql()

    assert "ON CONSTRAINT" in sql
    assert "DO NOTHING" in sql


def test_a_named_constraint_is_refused_when_not_spellable():
    dialect = NoConstraintDialect()
    with pytest.raises(UnsupportedFeatureError, match="cannot name a constraint"):
        _insert(
            dialect,
            OnConflictClause(dialect, None, do_nothing=True, conflict_constraint="ux_a"),
        ).to_sql()


def test_a_constraint_and_a_target_are_alternatives():
    dialect = DummyDialect()
    with pytest.raises(ValueError):
        OnConflictClause(
            dialect, ["a"], do_nothing=True, conflict_constraint="ux_a"
        )


def test_a_target_predicate_needs_a_target():
    dialect = DummyDialect()
    predicate = ComparisonPredicate(
        dialect, ">", Column(dialect, "b"), Parameter(dialect, 0)
    )
    with pytest.raises(ValueError):
        OnConflictClause(
            dialect, None, do_nothing=True, conflict_target_where=predicate
        )
