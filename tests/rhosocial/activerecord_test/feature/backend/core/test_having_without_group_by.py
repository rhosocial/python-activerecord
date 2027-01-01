# tests/rhosocial/activerecord_test/feature/backend/core/test_having_without_group_by.py
"""HAVING without GROUP BY is a per-dialect capability, not a blanket rule.

Some engines treat the whole result as one implicit group (e.g. SQLite,
PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, BigQuery). Others forbid the
shape (Firebird), gate it behind a server version/setting (ClickHouse), or are
left refused until official docs/real-server behavior confirm it (Snowflake).
The constructor consults ``supports_having_without_group_by()`` and the
formatter only emits the clause when the dialect accepts it.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    GroupByHavingClause,
    Parameter,
    count,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


def _count_gt_one(dialect):
    return ComparisonPredicate(dialect, ">", count(dialect, Column(dialect, "id")), Parameter(dialect, 1))


def test_unsupported_dialect_refuses_having_without_group_by():
    dialect = DummyDialect()

    assert dialect.supports_having_without_group_by() is False
    with pytest.raises(UnsupportedFeatureError, match="HAVING without GROUP BY"):
        GroupByHavingClause(dialect, group_by=[], having=_count_gt_one(dialect))


def test_sqlite_formats_having_without_group_by():
    dialect = SQLiteDialect()

    assert dialect.supports_having_without_group_by() is True
    sql, params = GroupByHavingClause(dialect, group_by=[], having=_count_gt_one(dialect)).to_sql()

    assert "GROUP BY" not in sql
    assert sql == 'HAVING COUNT("id") > ?'
    assert params == (1,)


# PostgreSQL is pinned in the postgres backend repository's own tests.
