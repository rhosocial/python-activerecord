# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/statements/test_on_conflict_semantics.py
"""SQLite's complete ON CONFLICT surface.

SQLite is the reference dialect with the widest clause vocabulary: DO NOTHING,
DO UPDATE SET ... WHERE, a partial-index target predicate, and -- from 3.35 --
multiple conflict clauses on one INSERT. It cannot name a constraint, and the
version gate closes multiple clauses below 3.35. Pure construction -- no
database.
"""

import pytest

from rhosocial.activerecord.backend.dialect import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    InsertStatement,
    MergeAction,
    MergeActionType,
    MergeStatement,
    OnConflictClause,
    Parameter,
    ValuesSource,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


def test_do_nothing():
    dialect = SQLiteDialect(version=(3, 53, 0))
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, "page")]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name"],
        source=source,
        on_conflict=OnConflictClause(dialect, ["name"], do_nothing=True),
    )
    sql, params = statement.to_sql()

    assert sql == 'INSERT INTO "counters" ("name") VALUES (?) ON CONFLICT ("name") DO NOTHING'
    assert params == ("page",)


def test_do_update_with_where():
    dialect = SQLiteDialect(version=(3, 53, 0))
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, "page")]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name"],
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["name"],
            update_assignments={"hits": Parameter(dialect, 2)},
            update_where=ComparisonPredicate(
                dialect, ">", Column(dialect, "hits", "counters"), Parameter(dialect, 0)
            ),
        ),
    )
    sql, params = statement.to_sql()

    assert sql == (
        'INSERT INTO "counters" ("name") VALUES (?) '
        'ON CONFLICT ("name") DO UPDATE SET "hits" = ? '
        'WHERE "counters"."hits" > ?'
    )
    assert params == ("page", 2, 0)


def test_a_partial_index_target_predicate():
    dialect = SQLiteDialect(version=(3, 53, 0))
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, "page")]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name"],
        source=source,
        on_conflict=OnConflictClause(
            dialect,
            ["name"],
            do_nothing=True,
            conflict_target_where=ComparisonPredicate(
                dialect, ">", Column(dialect, "hits"), Parameter(dialect, 0)
            ),
        ),
    )
    sql, params = statement.to_sql()

    assert sql == (
        'INSERT INTO "counters" ("name") VALUES (?) '
        'ON CONFLICT ("name") WHERE "hits" > ? DO NOTHING'
    )
    assert params == ("page", 0)


def test_multiple_clauses_from_3_35():
    dialect = SQLiteDialect(version=(3, 35, 0))
    source = ValuesSource(
        dialect,
        values_list=[[Parameter(dialect, "page"), Parameter(dialect, 1)]],
    )
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name", "hits"],
        source=source,
        on_conflict=[
            OnConflictClause(dialect, ["name"], do_nothing=True),
            OnConflictClause(dialect, ["hits"], do_nothing=True),
        ],
    )
    sql, params = statement.to_sql()

    assert sql == (
        'INSERT INTO "counters" ("name", "hits") VALUES (?, ?) '
        'ON CONFLICT ("name") DO NOTHING ON CONFLICT ("hits") DO NOTHING'
    )
    assert params == ("page", 1)


def test_multiple_clauses_below_3_35_are_refused():
    dialect = SQLiteDialect(version=(3, 34, 0))
    source = ValuesSource(
        dialect,
        values_list=[[Parameter(dialect, "page"), Parameter(dialect, 1)]],
    )
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name", "hits"],
        source=source,
        on_conflict=[
            OnConflictClause(dialect, ["name"], do_nothing=True),
            OnConflictClause(dialect, ["hits"], do_nothing=True),
        ],
    )

    with pytest.raises(UnsupportedFeatureError, match="multiple ON CONFLICT clauses"):
        statement.to_sql()


def test_a_named_constraint_is_refused():
    dialect = SQLiteDialect(version=(3, 53, 0))
    source = ValuesSource(dialect, values_list=[[Parameter(dialect, "page")]])
    statement = InsertStatement(
        dialect,
        into=Table(dialect, "counters"),
        columns=["name"],
        source=source,
        on_conflict=OnConflictClause(
            dialect, None, do_nothing=True, conflict_constraint="ux_counters_name"
        ),
    )

    with pytest.raises(UnsupportedFeatureError, match="cannot name a constraint"):
        statement.to_sql()


def test_sqlite_has_no_merge_statement():
    dialect = SQLiteDialect(version=(3, 53, 0))

    assert dialect.supports_merge_statement() is False


def test_a_merge_statement_is_refused():
    dialect = SQLiteDialect(version=(3, 53, 0))
    statement = MergeStatement(
        dialect,
        target_table=Table(dialect, "counters"),
        source=NamedRelationRef(dialect, Table(dialect, "staging")),
        on_condition=ComparisonPredicate(
            dialect,
            "=",
            Column(dialect, "name", "counters"),
            Column(dialect, "name", "staging"),
        ),
        when_matched=[
            MergeAction(
                dialect,
                MergeActionType.UPDATE,
                assignments={"hits": Column(dialect, "hits", "staging")},
            )
        ],
    )

    with pytest.raises(UnsupportedFeatureError, match="does not support MERGE"):
        statement.to_sql()
