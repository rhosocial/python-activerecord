# tests/rhosocial/activerecord_test/feature/query/joins/test_join_straight_support.py
"""STRAIGHT is an operation, not a spelling the query layer owns.

The join node carries :class:`JoinType.STRAIGHT`; the dialect renders the
MySQL phrase when it answers ``supports_straight_join()``, and refuses before
any SQL is sent otherwise.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import JoinClause
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts import JoinType
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


def _straight_clause(dialect) -> JoinClause:
    return JoinClause(
        dialect,
        left_table=NamedRelationRef(dialect, Table(dialect, "users")),
        right_table=NamedRelationRef(dialect, Table(dialect, "orders")),
        join_type=JoinType.STRAIGHT,
        using=["id"],
    )


def test_straight_is_refused_when_the_dialect_does_not_answer_for_it():
    dialect = DummyDialect()
    assert dialect.supports_straight_join() is False

    with pytest.raises(UnsupportedFeatureError, match="STRAIGHT_JOIN"):
        dialect.format_join_clause(_straight_clause(dialect))


def test_straight_uses_the_phrase_the_enum_names(monkeypatch):
    dialect = DummyDialect()
    monkeypatch.setattr(dialect, "supports_straight_join", lambda: True)

    sql, params = dialect.format_join_clause(_straight_clause(dialect))

    assert "STRAIGHT_JOIN" in sql
    assert JoinType.STRAIGHT.phrase == "STRAIGHT_JOIN"
    assert params == ()
