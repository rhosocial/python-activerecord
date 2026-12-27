# tests/rhosocial/activerecord_test/feature/backend/dummy/expression/test_named_argument_and_operator_predicate.py
"""Two nodes that used to be impossible to state without raw SQL.

``NamedArgument`` carries a *parameter name* and a typed value, so a call like
``f(query, width => 200)`` is expressible without embedding text; which
separator is written (``=>`` / ``:=``) is the dialect's answer, and a dialect
that has neither refuses the node by name.

``OperatorPredicate`` carries an operator that is a **member of a backend-owned
closed enum**, which is what lets a boolean-valued backend operator
(PGroonga's ``&@~``) stand in a ``WHERE`` clause by *type* rather than by
runtime tolerance. The DummyDialect maps no member, which is the refusal path.
"""
import enum

import pytest

from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    LogicalPredicate,
    NamedArgument,
    OperatorPredicate,
    Parameter,
    QueryStatement,
)
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.expression.bases.bases import SQLPredicate


class DemoOperator(str, enum.Enum):
    """A stand-in for a backend's closed operator vocabulary."""

    QUERY_MATCH = "&@~"
    MATCH = "&@"


class TestNamedArgument:
    """The name is an identifier, the value is a typed expression."""

    def test_name_must_be_a_plain_identifier(self, dummy_dialect: DummyDialect):
        for bad in ("a b", "a.b", 'a"b', "a -- b", "", "a;"):
            with pytest.raises(ValueError, match="plain identifier"):
                NamedArgument(dummy_dialect, bad, Parameter(dummy_dialect, 1))

    def test_name_must_be_a_string(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="name must be a str identifier"):
            NamedArgument(dummy_dialect, 7, Parameter(dummy_dialect, 1))

    def test_value_must_be_a_typed_expression(self, dummy_dialect: DummyDialect):
        """A bare Python value is refused, not turned into a Parameter here."""
        with pytest.raises(TypeError, match="value must be a BaseExpression"):
            NamedArgument(dummy_dialect, "width", 200)

    def test_a_dialect_without_named_arguments_refuses_the_node(
        self, dummy_dialect: DummyDialect
    ):
        node = NamedArgument(dummy_dialect, "width", Parameter(dummy_dialect, 200))

        assert dummy_dialect.named_argument_operator() is None
        with pytest.raises(UnsupportedFeatureError, match="named function arguments"):
            node.to_sql()


class TestOperatorPredicate:
    """The operator is a closed-set member; the node is a predicate by type."""

    def test_it_is_an_sql_predicate(self, dummy_dialect: DummyDialect):
        node = OperatorPredicate(
            dummy_dialect,
            DemoOperator.QUERY_MATCH,
            Column(dummy_dialect, "body"),
            Parameter(dummy_dialect, "x"),
        )

        assert isinstance(node, SQLPredicate)

    def test_a_bare_string_operator_is_refused(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="member of a backend operator enum"):
            OperatorPredicate(
                dummy_dialect,
                "&@~",
                Column(dummy_dialect, "body"),
                Parameter(dummy_dialect, "x"),
            )

    def test_operands_must_be_expressions(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="left must be a BaseExpression"):
            OperatorPredicate(
                dummy_dialect, DemoOperator.MATCH, "body", Parameter(dummy_dialect, "x")
            )
        with pytest.raises(TypeError, match="right must be a BaseExpression"):
            OperatorPredicate(
                dummy_dialect, DemoOperator.MATCH, Column(dummy_dialect, "body"), "x"
            )

    def test_an_unmapped_member_is_refused_by_name(self, dummy_dialect: DummyDialect):
        node = OperatorPredicate(
            dummy_dialect,
            DemoOperator.QUERY_MATCH,
            Column(dummy_dialect, "body"),
            Parameter(dummy_dialect, "x"),
        )

        with pytest.raises(UnsupportedFeatureError, match="QUERY_MATCH"):
            node.to_sql()

    def test_it_composes_with_a_logical_predicate_by_type(
        self, dummy_dialect: DummyDialect
    ):
        """A WHERE clause takes it because it is a predicate, not a value."""
        match = OperatorPredicate(
            dummy_dialect,
            DemoOperator.MATCH,
            Column(dummy_dialect, "body"),
            Parameter(dummy_dialect, "x"),
        )
        other = ComparisonPredicate(
            dummy_dialect,
            "eq",
            Column(dummy_dialect, "lang"),
            Parameter(dummy_dialect, "ja"),
        )
        combined = LogicalPredicate(dummy_dialect, "and", [match, other])

        assert isinstance(combined, SQLPredicate)
        assert isinstance(match, SQLPredicate)

    def test_it_reaches_a_where_clause_through_a_query_statement(
        self, dummy_dialect: DummyDialect, monkeypatch
    ):
        """With a symbol mapped, the node renders inside WHERE."""
        monkeypatch.setattr(dummy_dialect, "operator_symbol", lambda op: op.value)
        match = OperatorPredicate(
            dummy_dialect,
            DemoOperator.QUERY_MATCH,
            Column(dummy_dialect, "body"),
            Parameter(dummy_dialect, "groonga OR postgresql"),
        )
        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_="docs",
            where=match,
        )

        sql, params = query.to_sql()

        assert sql == 'SELECT "id" FROM "docs" WHERE "body" &@~ ?'
        assert params == ("groonga OR postgresql",)
