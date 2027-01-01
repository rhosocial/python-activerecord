# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/test_order_by_nulls.py
from rhosocial.activerecord.backend.expression import Column, OrderByItem
from rhosocial.activerecord.backend.expression.query_parts.query_parts import NullsOrder, SortDirection
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


def test_sqlite_nulls_ordering_capability_and_default():
    d = SQLiteDialect()
    assert d.supports_nulls_first_last() is True
    assert d.default_nulls_order(SortDirection.ASC) == NullsOrder.FIRST
    assert d.default_nulls_order(SortDirection.DESC) == NullsOrder.LAST
    # cover the string-direction branch
    assert d.default_nulls_order("asc") == NullsOrder.FIRST
    assert d.default_nulls_order("desc") == NullsOrder.LAST


def test_sqlite_nulls_first_last_version_gate():
    assert SQLiteDialect(version=(3, 29, 0)).supports_nulls_first_last() is False
    assert SQLiteDialect(version=(3, 30, 0)).supports_nulls_first_last() is True


def test_sqlite_renders_nulls_first_last():
    d = SQLiteDialect()
    sql, _ = OrderByItem(d, Column(d, "id"), "asc", "first").to_sql()
    assert sql == '"id" ASC NULLS FIRST'
    sql, _ = OrderByItem(d, Column(d, "id"), "desc", "last").to_sql()
    assert sql == '"id" DESC NULLS LAST'
