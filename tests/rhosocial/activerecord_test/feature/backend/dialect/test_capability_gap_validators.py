# tests/rhosocial/activerecord_test/feature/backend/dialect/test_capability_gap_validators.py
"""Declared-but-unconsulted capability probes now gate their formatter.

Each test uses real statements and real dialect subclasses that flip only the
one capability under test -- no monkeypatching of the formatter.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    MergeAction,
    MergeActionType,
    MergeStatement,
)
from rhosocial.activerecord.backend.expression.objects import Index, Table, View
from rhosocial.activerecord.backend.expression.sources.query_sources import ValuesExpression
from rhosocial.activerecord.backend.expression.statements import CreateIndexStatement, DropViewStatement
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class NoMergeDialect(DummyDialect):
    def supports_merge_statement(self) -> bool:
        return False


class NoUniqueIndexDialect(DummyDialect):
    def supports_unique_index(self) -> bool:
        return False


class NoDropViewDialect(DummyDialect):
    def supports_drop_view(self) -> bool:
        return False


def test_merge_statement_probe_gates_the_formatter():
    dialect = NoMergeDialect()
    expr = MergeStatement(
        dialect,
        target_table=Table(dialect, "products"),
        source=ValuesExpression(dialect, [(1,)], "src", ["id"]),
        on_condition=ComparisonPredicate(
            dialect, "=", Column(dialect, "id", "p"), Column(dialect, "id", "src")
        ),
        when_matched=[MergeAction(dialect, action_type=MergeActionType.DELETE)],
    )

    with pytest.raises(UnsupportedFeatureError):
        dialect.validate_merge_statement_gate(expr)
    with pytest.raises(UnsupportedFeatureError):
        expr.to_sql()


def test_unique_index_probe_gates_the_formatter_only_for_unique_indexes():
    dialect = NoUniqueIndexDialect()
    plain = CreateIndexStatement(
        dialect, index=Index(dialect, "idx_plain"), table=Table(dialect, "users"), columns=["email"]
    )
    unique = CreateIndexStatement(
        dialect, index=Index(dialect, "idx_unique"), table=Table(dialect, "users"),
        columns=["email"], unique=True,
    )

    assert dialect.validate_create_index_unique_supported(plain) is True
    assert plain.to_sql()[0].startswith("CREATE INDEX")

    with pytest.raises(UnsupportedFeatureError):
        dialect.validate_create_index_unique_supported(unique)
    with pytest.raises(UnsupportedFeatureError):
        unique.to_sql()


def test_drop_view_probe_gates_the_formatter():
    dialect = NoDropViewDialect()
    expr = DropViewStatement(dialect, view=View(dialect, "old_view"))

    with pytest.raises(UnsupportedFeatureError):
        dialect.validate_drop_view_supported(expr)
    with pytest.raises(UnsupportedFeatureError):
        expr.to_sql()


def test_new_validators_pass_on_the_supporting_dialect():
    dialect = DummyDialect()
    merge = MergeStatement(
        dialect,
        target_table=Table(dialect, "products"),
        source=ValuesExpression(dialect, [(1,)], "src", ["id"]),
        on_condition=ComparisonPredicate(
            dialect, "=", Column(dialect, "id", "p"), Column(dialect, "id", "src")
        ),
        when_matched=[MergeAction(dialect, action_type=MergeActionType.DELETE)],
    )
    index = CreateIndexStatement(
        dialect, index=Index(dialect, "idx_unique"), table=Table(dialect, "users"),
        columns=["email"], unique=True,
    )
    view = DropViewStatement(dialect, view=View(dialect, "old_view"))

    assert dialect.validate_merge_statement_gate(merge) is True
    assert dialect.validate_create_index_unique_supported(index) is True
    assert dialect.validate_drop_view_supported(view) is True
