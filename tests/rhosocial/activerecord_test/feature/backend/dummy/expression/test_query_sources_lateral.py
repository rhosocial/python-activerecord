# tests/rhosocial/activerecord_test/feature/backend/dummy/expression/test_query_sources_lateral.py
import pytest

from rhosocial.activerecord.backend.expression import (
    Column,
    Parameter,
    Subquery,
    FunctionCall,
    QueryStatement,
)
from rhosocial.activerecord.backend.expression.query_parts import JoinClause, JoinType
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression.sources.query_sources import (
    LateralExpression,
    SetOperation,
    TableFunctionExpression,
    ValuesExpression,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.expression.objects import Table


class TestLateralExpression:
    """Tests for LateralExpression representing a LATERAL table source."""

    def test_lateral_subquery_basic(self, dummy_dialect: DummyDialect):
        """Test basic LATERAL subquery expression."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT user_id, order_date FROM orders WHERE user_id = users.id LIMIT ?", (5,)
        )

        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="user_orders")

        sql, params = lateral_expr.to_sql()

        assert sql == (
            'LATERAL (SELECT user_id, order_date FROM orders '
            'WHERE user_id = users.id LIMIT ?) AS "user_orders"'
        )
        assert params == (5,)

    def test_lateral_table_function(self, dummy_dialect: DummyDialect):
        """Test LATERAL with a table function expression."""
        table_func = TableFunctionExpression(
            dummy_dialect, "UNNEST", Parameter(dummy_dialect, [1, 2, 3])
        )

        lateral_expr = LateralExpression(dummy_dialect, expression=table_func, alias="lateral_unnest")

        sql, params = lateral_expr.to_sql()

        assert sql == 'LATERAL UNNEST(?) AS "lateral_unnest"'
        assert params == ([1, 2, 3],)

    def test_lateral_source_carries_no_join_phrase(self, dummy_dialect: DummyDialect):
        """The join phrase belongs to JoinClause, never to the source."""
        lateral_query = Subquery(dummy_dialect, "SELECT * FROM related_table WHERE parent_id = main_table.id", ())

        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="related_data")

        sql, params = lateral_expr.to_sql()

        assert sql == 'LATERAL (SELECT * FROM related_table WHERE parent_id = main_table.id) AS "related_data"'
        assert "CROSS" not in sql.upper()
        assert "INNER" not in sql.upper()
        assert params == ()

    def test_lateral_joined_via_cross_join(self, dummy_dialect: DummyDialect):
        """A lateral right side joined through JoinClause renders the join."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT item_id, quantity FROM order_items WHERE order_id = orders.id", ()
        )
        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="items")

        join = JoinClause(
            dummy_dialect,
            left_table=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "orders"), alias="o"),
            right_table=lateral_expr,
            join_type=JoinType.CROSS,
        )

        sql, params = join.to_sql()

        assert sql == (
            '"orders" AS "o" CROSS JOIN LATERAL '
            '(SELECT item_id, quantity FROM order_items WHERE order_id = orders.id) AS "items"'
        )
        assert params == ()

    def test_lateral_joined_via_inner_join(self, dummy_dialect: DummyDialect):
        """A lateral may be joined with ON just like any other row source."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT item_id, quantity FROM order_items WHERE order_id = orders.id", ()
        )
        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="items")

        join = JoinClause(
            dummy_dialect,
            left_table=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "orders"), alias="o"),
            right_table=lateral_expr,
            join_type=JoinType.INNER,
            using=["order_id"],
        )

        sql, params = join.to_sql()

        assert (
            "INNER JOIN LATERAL "
            '(SELECT item_id, quantity FROM order_items WHERE order_id = orders.id) AS "items"'
        ) in sql
        assert 'USING ("order_id")' in sql
        assert params == ()

    def test_lateral_with_different_join_types(self, dummy_dialect: DummyDialect):
        """Every join kind is carried by JoinClause, not by the lateral source."""
        lateral_query = Subquery(dummy_dialect, "SELECT 1 as dummy", ())

        for join_type in (JoinType.CROSS, JoinType.INNER, JoinType.LEFT, JoinType.RIGHT):
            lateral_expr = LateralExpression(
                dummy_dialect, expression=lateral_query, alias=f"lateral_{join_type.value}"
            )
            join = JoinClause(
                dummy_dialect,
                left_table=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "base")),
                right_table=lateral_expr,
                join_type=join_type,
                using=None if join_type is JoinType.CROSS else ["id"],
            )

            sql, params = join.to_sql()

            assert f'{join_type.phrase} LATERAL (SELECT 1 as dummy) AS "lateral_{join_type.value}"' in sql
            assert params == ()

    def test_sole_lateral_from_source_is_refused(self, dummy_dialect: DummyDialect):
        """A lateral has no left relation when it is the only FROM source."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT COUNT(*) as order_count FROM orders WHERE user_id = users.id", ()
        )
        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="user_stats")

        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "order_count", table="user_stats")],
            from_=lateral_expr,
        )
        with pytest.raises(ValueError, match="LATERAL"):
            query.to_sql()

    def test_lateral_first_in_from_list_is_refused(self, dummy_dialect: DummyDialect):
        """The first item of a FROM list has no left relation either."""
        lateral_expr = LateralExpression(
            dummy_dialect, expression=Subquery(dummy_dialect, "SELECT 1", ()), alias="first"
        )
        base = NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users"))

        query = QueryStatement(dummy_dialect, select=[Column(dummy_dialect, "id")], from_=[lateral_expr, base])
        with pytest.raises(ValueError, match="LATERAL"):
            query.to_sql()

    def test_lateral_in_from_list_renders_comma_source(self, dummy_dialect: DummyDialect):
        """A lateral after a base source is a legal comma-list item."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT COUNT(*) as order_count FROM orders WHERE user_id = users.id", ()
        )
        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="user_stats")
        base = NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users"), alias="u")

        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "order_count", table="user_stats")],
            from_=[base, lateral_expr],
        )

        sql, params = query.to_sql()

        assert sql == (
            'SELECT "user_stats"."order_count" FROM "users" AS "u", '
            'LATERAL (SELECT COUNT(*) as order_count FROM orders WHERE user_id = users.id) AS "user_stats"'
        )
        assert "CROSS JOIN" not in sql
        assert params == ()

    def test_lateral_as_from_source_join(self, dummy_dialect: DummyDialect):
        """A full query joins a base table to a lateral source."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT COUNT(*) as order_count FROM orders WHERE user_id = users.id", ()
        )
        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="user_stats")
        base = NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users"), alias="u")
        join = JoinClause(
            dummy_dialect,
            left_table=base,
            right_table=lateral_expr,
            join_type=JoinType.CROSS,
        )

        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "order_count", table="user_stats")],
            from_=join,
        )

        sql, params = query.to_sql()

        assert sql == (
            'SELECT "user_stats"."order_count" FROM "users" AS "u" CROSS JOIN LATERAL '
            '(SELECT COUNT(*) as order_count FROM orders WHERE user_id = users.id) AS "user_stats"'
        )
        assert params == ()

    def test_lateral_join_type_word_form_is_not_a_join_type(self, dummy_dialect: DummyDialect):
        """``CROSS JOIN LATERAL`` is not a join type word form; the join type is CROSS."""
        lateral_expr = LateralExpression(
            dummy_dialect, expression=Subquery(dummy_dialect, "SELECT 1", ()), alias="w"
        )
        with pytest.raises(ValueError, match="type words are"):
            JoinClause(
                dummy_dialect,
                left_table=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users")),
                right_table=lateral_expr,
                join_type="CROSS JOIN LATERAL",
            )

    def test_lateral_with_values_expression(self, dummy_dialect: DummyDialect):
        """Test LATERAL with an unaliased ValuesExpression."""
        values_expr = ValuesExpression(
            dummy_dialect, values=[(1, "test"), (2, "data")], column_names=["id", "name"]
        )

        lateral_expr = LateralExpression(dummy_dialect, expression=values_expr, alias="lateral_values")

        sql, params = lateral_expr.to_sql()

        assert sql.startswith("LATERAL ")
        assert 'AS "lateral_values"' in sql
        assert params == (1, "test", 2, "data")

    def test_lateral_expression_complex_subquery(self, dummy_dialect: DummyDialect):
        """Test LATERAL with complex subquery involving functions."""
        complex_query = QueryStatement(
            dummy_dialect,
            select=[
                FunctionCall(dummy_dialect, "SUM", Column(dummy_dialect, "amount")),
                Column(dummy_dialect, "category"),
            ],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "transactions")),
        )
        subquery = Subquery(dummy_dialect, complex_query)

        lateral_expr = LateralExpression(dummy_dialect, expression=subquery, alias="aggregated_data")

        sql, params = lateral_expr.to_sql()

        assert sql.startswith("LATERAL (SELECT ")
        assert sql.endswith(') AS "aggregated_data"')
        assert params == ()

    def test_lateral_expression_parameters_handling(self, dummy_dialect: DummyDialect):
        """Test that parameters from lateral expression are properly handled."""
        lateral_query = Subquery(dummy_dialect, "SELECT * FROM table WHERE col1 = ? AND col2 = ?", ("value1", "value2"))

        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="param_lateral")

        sql, params = lateral_expr.to_sql()

        assert 'LATERAL (SELECT * FROM table WHERE col1 = ? AND col2 = ?) AS "param_lateral"' == sql
        assert params == ("value1", "value2")

    def test_lateral_with_alias_formatting(self, dummy_dialect: DummyDialect):
        """Test alias formatting for lateral expressions."""
        lateral_query = Subquery(dummy_dialect, "SELECT NULL as empty", ())

        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query, alias="formatted_alias")

        sql, params = lateral_expr.to_sql()

        assert sql == 'LATERAL (SELECT NULL as empty) AS "formatted_alias"'
        assert params == ()

    def test_lateral_without_alias(self, dummy_dialect: DummyDialect):
        """Test LATERAL expression without alias."""
        lateral_query = Subquery(
            dummy_dialect, "SELECT user_id, order_date FROM orders WHERE user_id = users.id LIMIT ?", (5,)
        )

        lateral_expr = LateralExpression(dummy_dialect, expression=lateral_query)

        sql, params = lateral_expr.to_sql()

        assert sql == "LATERAL (SELECT user_id, order_date FROM orders WHERE user_id = users.id LIMIT ?)"
        assert params == (5,)

    def test_aliased_inner_expression_is_refused(self, dummy_dialect: DummyDialect):
        """The alias belongs to the lateral source, not to its wrapped expression."""
        aliased_inner = TableFunctionExpression(
            dummy_dialect, "UNNEST", Parameter(dummy_dialect, [1, 2, 3]), alias="inner_name"
        )
        with pytest.raises(ValueError, match="unaliased"):
            LateralExpression(dummy_dialect, expression=aliased_inner, alias="outer_name")

    def test_non_expression_inner_is_refused(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="BaseExpression"):
            LateralExpression(dummy_dialect, expression="SELECT 1", alias="w")


class TestJoinClauseSidesAcceptRowSources:
    """JoinClause accepts row sources and never stringifies an unknown object."""

    @staticmethod
    def _base(dialect):
        return NamedRelationRef(dialect, Table(dialect, "users"), alias="u")

    @pytest.mark.parametrize("bad", [object(), 123, {"table": "x"}])
    def test_non_source_on_left_raises_type_error(self, dummy_dialect: DummyDialect, bad):
        with pytest.raises(TypeError, match="left_table"):
            JoinClause(dummy_dialect, left_table=bad, right_table=self._base(dummy_dialect))

    @pytest.mark.parametrize("bad", [object(), 123, {"table": "x"}])
    def test_non_source_on_right_raises_type_error(self, dummy_dialect: DummyDialect, bad):
        with pytest.raises(TypeError, match="right_table"):
            JoinClause(dummy_dialect, left_table=self._base(dummy_dialect), right_table=bad)

    def test_bare_table_object_is_not_a_row_source(self, dummy_dialect: DummyDialect):
        raw_table = Table(dummy_dialect, "raw")
        with pytest.raises(TypeError, match="left_table"):
            JoinClause(dummy_dialect, left_table=raw_table, right_table=self._base(dummy_dialect))

    def test_object_repr_never_reaches_rendered_sql(self, dummy_dialect: DummyDialect):
        """Values, functions, lateral, set operations and joins all render as sources."""
        values = ValuesExpression(dummy_dialect, values=[(1,)], column_names=["id"])
        table_function = TableFunctionExpression(dummy_dialect, "GENERATE_SERIES", Parameter(dummy_dialect, 1))
        lateral = LateralExpression(dummy_dialect, Subquery(dummy_dialect, "SELECT 1"), alias="w")
        set_op = SetOperation(
            dummy_dialect,
            op="union",
            left=Subquery(dummy_dialect, "SELECT 1", ()),
            right=Subquery(dummy_dialect, "SELECT 2", ()),
        )
        for source in (values, table_function, lateral, set_op):
            join = JoinClause(
                dummy_dialect,
                left_table=self._base(dummy_dialect),
                right_table=source,
                join_type=JoinType.CROSS,
            )
            sql, _ = join.to_sql()
            assert "<rhosocial." not in sql
            assert "object at 0x" not in sql
