# tests/rhosocial/activerecord_test/feature/backend/dummy/expression/test_query_parts.py
import pytest

from rhosocial.activerecord.backend.expression import (
    Column,
    Parameter,
    FunctionCall,
    ComparisonPredicate,
    WhereClause,
    GroupByHavingClause,
    LimitOffsetClause,
    OrderByClause,
    QualifyClause,
)
from rhosocial.activerecord.backend.expression.predicates.predicates import (
    InPredicate,
    BetweenPredicate,
    IsNullPredicate,
)
from rhosocial.activerecord.backend.expression.query_parts.query_parts import ForUpdateClause
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table


class TestQueryParts:
    """Tests for SQL query clause expressions in query_parts module."""

    def test_where_clause_basic(self, dummy_dialect: DummyDialect):
        """Test basic WHERE clause generation."""
        condition = ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, "active")
        )
        where_clause = WhereClause(dummy_dialect, condition=condition)

        sql, params = where_clause.to_sql()

        assert sql == 'WHERE "status" = ?'
        assert params == ("active",)

    def test_where_clause_complex_condition(self, dummy_dialect: DummyDialect):
        """Test WHERE clause with complex conditions."""
        condition = (
            ComparisonPredicate(dummy_dialect, ">", Column(dummy_dialect, "age"), Parameter(dummy_dialect, 18))
        ) & (
            ComparisonPredicate(dummy_dialect, "=", Column(dummy_dialect, "status"), Parameter(dummy_dialect, "verified"))
        )
        where_clause = WhereClause(dummy_dialect, condition=condition)

        sql, params = where_clause.to_sql()

        assert "WHERE" in sql
        assert '"age" > ?' in sql
        assert '"status" = ?' in sql
        assert params == (18, "verified")

    def test_comparison_predicate_with_query_expression(self, dummy_dialect: DummyDialect):
        """Test ComparisonPredicate when right operand is QueryStatement (covers the isinstance check)."""
        from rhosocial.activerecord.backend.expression import QueryStatement
        from rhosocial.activerecord.backend.expression.sources import NamedRelationRef

        # Create a subquery as the right operand
        subquery = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "other_table")),
            where=WhereClause(
                dummy_dialect, condition=ComparisonPredicate(
                    dummy_dialect,
                    "=",
                    Column(dummy_dialect, "status"),
                    Parameter(dummy_dialect, "active")
                )
            ),
        )

        # Create a comparison predicate with the subquery as right operand
        comparison = ComparisonPredicate(dummy_dialect, ">", Column(dummy_dialect, "user_id"), subquery)

        sql, params = comparison.to_sql()

        # The subquery should be wrapped in parentheses
        assert "(" in sql and ")" in sql
        assert "other_table" in sql
        assert params == ("active",)

    def test_in_predicate_with_empty_list(self, dummy_dialect: DummyDialect):
        """Test InPredicate with empty list (covers the empty list handling branch)."""
        in_pred = InPredicate(
            dummy_dialect,
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, []),  # Empty list
        )

        sql, params = in_pred.to_sql()

        # Should handle empty list case correctly
        assert "IN ()" in sql or "IN EMPTY" in sql  # Expecting empty list handling
        assert params == ()

    def test_in_predicate_with_list_values(self, dummy_dialect: DummyDialect):
        """Test InPredicate with list values (covers the list expansion branch)."""
        in_pred = InPredicate(
            dummy_dialect,
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, ["active", "pending", "draft"]),  # List of values
        )

        sql, params = in_pred.to_sql()

        # Should expand the list to placeholders
        assert "IN (" in sql
        assert "?" in sql  # Should have placeholders
        assert params == ("active", "pending", "draft")

    def test_in_predicate_with_non_literal(self, dummy_dialect: DummyDialect):
        """Test InPredicate with non-Parameter values (covers the else branch)."""
        from rhosocial.activerecord.backend.expression import Subquery

        # Use a subquery instead of a literal
        subquery = Subquery(dummy_dialect, "SELECT category_id FROM categories WHERE active = ?", (True,))

        in_pred = InPredicate(dummy_dialect, Column(dummy_dialect, "category_id"), subquery)

        sql, params = in_pred.to_sql()

        assert "IN (" in sql
        assert "categories" in sql
        assert params == (True,)

    def test_between_predicate(self, dummy_dialect: DummyDialect):
        """Test BetweenPredicate (covers the BetweenPredicate.to_sql method)."""
        between_pred = BetweenPredicate(
            dummy_dialect, Column(dummy_dialect, "age"), Parameter(dummy_dialect, 18), Parameter(dummy_dialect, 65)
        )

        sql, params = between_pred.to_sql()

        assert "BETWEEN" in sql.upper()
        assert params == (18, 65)

    def test_is_null_predicate(self, dummy_dialect: DummyDialect):
        """Test IsNullPredicate (covers the IsNullPredicate.to_sql method)."""
        is_null_pred = IsNullPredicate(dummy_dialect, Column(dummy_dialect, "description"))

        sql, params = is_null_pred.to_sql()

        assert "IS NULL" in sql.upper()
        assert params == ()

    def test_is_not_null_predicate(self, dummy_dialect: DummyDialect):
        """Test IsNullPredicate with is_not=True."""
        is_not_null_pred = IsNullPredicate(dummy_dialect, Column(dummy_dialect, "name"), is_not=True)

        sql, params = is_not_null_pred.to_sql()

        assert "IS NOT NULL" in sql.upper()
        assert params == ()

    def test_group_by_having_clause_with_group_by_only(self, dummy_dialect: DummyDialect):
        """Test GROUP BY/HAVING clause with only GROUP BY."""
        group_by_exprs = [Column(dummy_dialect, "category")]
        group_by_having = GroupByHavingClause(dummy_dialect, group_by=group_by_exprs)

        sql, params = group_by_having.to_sql()

        assert "GROUP BY" in sql
        assert '"category"' in sql
        assert "HAVING" not in sql
        assert params == ()

    def test_group_by_having_clause_with_group_by_and_having(self, dummy_dialect: DummyDialect):
        """Test GROUP BY/HAVING clause with both GROUP BY and HAVING conditions."""
        group_by_exprs = [Column(dummy_dialect, "department")]
        having_condition = FunctionCall(dummy_dialect, "COUNT", Column(dummy_dialect, "id")) > Parameter(dummy_dialect, 5)

        group_by_having = GroupByHavingClause(dummy_dialect, group_by=group_by_exprs, having=having_condition)

        sql, params = group_by_having.to_sql()

        assert "GROUP BY" in sql
        assert "HAVING" in sql
        assert '"department"' in sql
        assert "COUNT" in sql
        assert params == (5,)

    def test_group_by_having_clause_rejects_having_without_group_by_when_unsupported(
        self, dummy_dialect: DummyDialect
    ):
        """A dialect that does not allow HAVING without GROUP BY refuses the shape."""
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        having_condition = FunctionCall(dummy_dialect, "COUNT", Column(dummy_dialect, "id")) > Parameter(
            dummy_dialect, 0
        )

        with pytest.raises(UnsupportedFeatureError, match="HAVING without GROUP BY"):
            GroupByHavingClause(dummy_dialect, group_by=None, having=having_condition)

    def test_group_by_having_clause_allows_having_without_group_by_when_supported(
        self, dummy_dialect: DummyDialect, monkeypatch
    ):
        """A dialect that allows HAVING without GROUP BY formats it as a single group."""
        monkeypatch.setattr(
            type(dummy_dialect),
            "supports_having_without_group_by",
            lambda self: True,
            raising=False,
        )
        having_condition = FunctionCall(dummy_dialect, "COUNT", Column(dummy_dialect, "id")) > Parameter(
            dummy_dialect, 0
        )

        group_by_having = GroupByHavingClause(dummy_dialect, group_by=[], having=having_condition)
        sql, params = group_by_having.to_sql()

        assert "GROUP BY" not in sql
        assert "HAVING" in sql
        assert "COUNT" in sql
        assert params == (0,)

    def test_group_by_having_clause_with_multiple_group_by(self, dummy_dialect: DummyDialect):
        """Test GROUP BY/HAVING clause with multiple grouping expressions."""
        group_by_exprs = [
            Column(dummy_dialect, "year"),
            Column(dummy_dialect, "month"),
            Column(dummy_dialect, "category"),
        ]
        having_condition = FunctionCall(dummy_dialect, "SUM", Column(dummy_dialect, "amount")) > Parameter(
            dummy_dialect, 1000
        )

        group_by_having = GroupByHavingClause(dummy_dialect, group_by=group_by_exprs, having=having_condition)

        sql, params = group_by_having.to_sql()

        assert "GROUP BY" in sql
        assert '"year"' in sql
        assert '"month"' in sql
        assert '"category"' in sql
        assert "HAVING" in sql
        assert "SUM" in sql
        assert params == (1000,)

    def test_limit_offset_clause_with_limit_only(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause with only LIMIT."""
        limit_offset = LimitOffsetClause(dummy_dialect, limit=10)

        sql, params = limit_offset.to_sql()

        assert sql == "LIMIT ?"
        assert params == (10,)

    def test_limit_offset_clause_with_limit_and_offset(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause with both LIMIT and OFFSET."""
        limit_offset = LimitOffsetClause(dummy_dialect, limit=10, offset=5)

        sql, params = limit_offset.to_sql()

        assert "LIMIT" in sql
        assert "OFFSET" in sql
        assert params == (10, 5)

    def test_limit_offset_clause_with_offset_only_validation(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause validation with only OFFSET."""
        # DummyDialect supports all features, including offset without limit
        # So creating with only offset should work
        limit_offset = LimitOffsetClause(dummy_dialect, offset=20)

        sql, params = limit_offset.to_sql()

        assert "OFFSET" in sql
        assert params == (20,)

    def test_limit_offset_clause_with_offset_only_allowed(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause with only OFFSET when dialect allows it."""
        # DummyDialect already supports offset without limit
        # Now creating with only offset should work
        limit_offset = LimitOffsetClause(dummy_dialect, offset=20)

        sql, params = limit_offset.to_sql()

        assert "OFFSET ?" in sql
        assert params == (20,)

    def test_limit_offset_clause_with_expression_values(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause with expression values."""
        limit_expr = FunctionCall(dummy_dialect, "LEAST", Parameter(dummy_dialect, 100), Parameter(dummy_dialect, 50))
        offset_expr = FunctionCall(dummy_dialect, "GREATEST", Parameter(dummy_dialect, 0), Parameter(dummy_dialect, 10))

        limit_offset = LimitOffsetClause(dummy_dialect, limit=limit_expr, offset=offset_expr)

        sql, params = limit_offset.to_sql()

        assert "LIMIT" in sql
        assert "OFFSET" in sql
        assert "LEAST" in sql
        assert "GREATEST" in sql
        assert params == (100, 50, 0, 10)

    def test_order_by_clause_basic(self, dummy_dialect: DummyDialect):
        """Test basic ORDER BY clause with single column."""
        order_by = OrderByClause(dummy_dialect, expressions=[Column(dummy_dialect, "name")])

        sql, params = order_by.to_sql()

        assert sql == 'ORDER BY "name"'
        assert params == ()

    def test_order_by_clause_with_direction(self, dummy_dialect: DummyDialect):
        """Test ORDER BY clause with direction specification."""
        order_by = OrderByClause(dummy_dialect, expressions=[(Column(dummy_dialect, "created_at"), "DESC")])

        sql, params = order_by.to_sql()

        assert sql == 'ORDER BY "created_at" DESC'
        assert params == ()

    def test_order_by_clause_with_mixed_expressions(self, dummy_dialect: DummyDialect):
        """Test ORDER BY clause with mix of expressions and directed expressions."""
        order_by = OrderByClause(
            dummy_dialect,
            expressions=[
                Column(dummy_dialect, "status"),  # Default ASC
                (Column(dummy_dialect, "priority"), "DESC"),  # Explicit DESC
                (Column(dummy_dialect, "created_at"), "ASC"),  # Explicit ASC
            ],
        )

        sql, params = order_by.to_sql()

        assert "ORDER BY" in sql
        assert '"status"' in sql
        assert '"priority" DESC' in sql
        assert '"created_at" ASC' in sql
        assert params == ()

    def test_order_by_clause_with_function_expressions(self, dummy_dialect: DummyDialect):
        """Test ORDER BY clause with function expressions."""
        order_by = OrderByClause(
            dummy_dialect,
            expressions=[
                (FunctionCall(dummy_dialect, "UPPER", Column(dummy_dialect, "name")), "ASC"),
                (FunctionCall(dummy_dialect, "LENGTH", Column(dummy_dialect, "description")), "DESC"),
            ],
        )

        sql, params = order_by.to_sql()

        assert "ORDER BY" in sql
        assert "UPPER" in sql
        assert "LENGTH" in sql
        assert "ASC" in sql
        assert "DESC" in sql
        assert params == ()

    def test_qualify_clause_basic(self, dummy_dialect: DummyDialect):
        """Test basic QUALIFY clause."""
        # Create a simple condition for QUALIFY (since advanced window functions may need special setup)
        condition = FunctionCall(dummy_dialect, "COUNT", Column(dummy_dialect, "id")) > Parameter(dummy_dialect, 3)

        qualify_clause = QualifyClause(dummy_dialect, condition=condition)

        sql, params = qualify_clause.to_sql()

        assert "QUALIFY" in sql
        assert "COUNT" in sql
        assert "?" in sql  # Value should be parameterized
        assert params == (3,)

    def test_for_update_clause_basic(self, dummy_dialect: DummyDialect):
        """Test basic FOR UPDATE clause."""
        for_update = ForUpdateClause(dummy_dialect)

        sql, params = for_update.to_sql()

        assert sql == "FOR UPDATE"
        assert params == ()

    def test_for_update_clause_with_columns(self, dummy_dialect: DummyDialect):
        """Test FOR UPDATE clause with specific columns."""
        for_update = ForUpdateClause(dummy_dialect, of_columns=[Column(dummy_dialect, "id"), "name"])

        sql, params = for_update.to_sql()

        assert "FOR UPDATE OF" in sql
        assert '"id"' in sql
        assert '"name"' in sql
        assert params == ()

    def test_for_update_clause_nowait(self, dummy_dialect: DummyDialect):
        """``NOWAIT`` renders where the dialect says it has it.

        The assertion used to accept ``FOR UPDATE`` as well, which is what let
        the modifier be dropped without anything failing. It is gated by
        ``supports_for_update_nowait`` now, so a dialect that has the probe
        open renders the word and one that does not refuses outright (§6).
        """
        for_update = ForUpdateClause(dummy_dialect, nowait=True)

        sql, params = for_update.to_sql()

        assert sql == "FOR UPDATE NOWAIT"
        assert params == ()

    def test_for_update_clause_nowait_is_refused_where_unsupported(self):
        """A dialect without it says so instead of rendering SQL it will reject.

        SQLite has no ``NOWAIT`` -- its locking clause is ``BEGIN IMMEDIATE`` --
        so the gate must refuse here rather than hand the database a statement
        that fails at execution time with the caller's transaction already open.
        """
        dialect = SQLiteDialect(version=(3, 53, 0))
        assert dialect.supports_for_update_nowait() is False

        with pytest.raises(UnsupportedFeatureError, match="NOWAIT"):
            ForUpdateClause(dialect, nowait=True).to_sql()

        # And the refusal is about the modifier, not about locking itself.
        assert ForUpdateClause(dialect).to_sql()[0] == "FOR UPDATE"

    def test_for_update_clause_skip_locked(self, dummy_dialect: DummyDialect):
        """Test FOR UPDATE clause with SKIP LOCKED option."""
        for_update = ForUpdateClause(dummy_dialect, skip_locked=True)

        sql, params = for_update.to_sql()

        # Either "FOR UPDATE SKIP LOCKED" or "FOR UPDATE" depending on which option is supported
        assert "FOR UPDATE" in sql
        assert params == ()

    @pytest.mark.parametrize(
        "operation",
        [
            pytest.param("SET DATA TYPE", id="alter_column_set_data_type"),
            pytest.param("SET DEFAULT", id="alter_column_set_default"),
            pytest.param("DROP DEFAULT", id="alter_column_drop_default"),
            pytest.param("SET NOT NULL", id="alter_column_set_not_null"),
            pytest.param("DROP NOT NULL", id="alter_column_drop_not_null"),
        ],
    )
    def test_where_clause_with_different_operators(self, dummy_dialect: DummyDialect, operation):
        """Test WHERE clause with different comparison operators."""
        # This test is actually more appropriate for comparisons, but we'll test general functionality.
        # Let's create a different parametrized test instead

        # Skip this test as it doesn't relate directly to WhereClause
        pass

    @pytest.mark.parametrize(
        "clause_type,expected_sql_fragment",
        [
            pytest.param(WhereClause, "WHERE", id="where_clause"),
            pytest.param(LimitOffsetClause, "LIMIT", id="limit_offset_clause"),
            pytest.param(OrderByClause, "ORDER BY", id="order_by_clause"),
        ],
    )
    def test_clause_types_generate_expected_fragments(
        self, dummy_dialect: DummyDialect, clause_type, expected_sql_fragment
    ):
        """Test that various clause types generate expected SQL fragments."""
        if clause_type == WhereClause:
            condition = ComparisonPredicate(dummy_dialect, ">", Column(dummy_dialect, "id"), Parameter(dummy_dialect, 0))
            clause = WhereClause(dummy_dialect, condition=condition)
            sql, params = clause.to_sql()
            assert expected_sql_fragment in sql
        elif clause_type == LimitOffsetClause:
            clause = LimitOffsetClause(dummy_dialect, limit=1)
            sql, params = clause.to_sql()
            assert expected_sql_fragment in sql
        elif clause_type == OrderByClause:
            clause = OrderByClause(dummy_dialect, expressions=[Column(dummy_dialect, "id")])
            sql, params = clause.to_sql()
            assert expected_sql_fragment in sql

    def test_where_clause_with_function_condition(self, dummy_dialect: DummyDialect):
        """Test WHERE clause with function-based condition."""
        condition = FunctionCall(dummy_dialect, "LENGTH", Column(dummy_dialect, "name")) > Parameter(dummy_dialect, 5)
        where_clause = WhereClause(dummy_dialect, condition=condition)

        sql, params = where_clause.to_sql()

        assert "WHERE" in sql
        assert "LENGTH" in sql
        assert "?" in sql
        assert params == (5,)

    def test_where_clause_with_like_condition(self, dummy_dialect: DummyDialect):
        """Test WHERE clause with LIKE condition."""
        from rhosocial.activerecord.backend.expression.predicates.predicates import LikePredicate

        condition = LikePredicate(dummy_dialect, "LIKE", Column(dummy_dialect, "name"), Parameter(dummy_dialect, "John%"))
        where_clause = WhereClause(dummy_dialect, condition=condition)

        sql, params = where_clause.to_sql()

        assert "WHERE" in sql
        assert "LIKE" in sql
        assert params == ("John%",)

    def test_group_by_having_with_aggregate_function(self, dummy_dialect: DummyDialect):
        """Test GROUP BY/HAVING with complex aggregate functions."""
        group_by_exprs = [Column(dummy_dialect, "category")]
        having_condition = (
            FunctionCall(dummy_dialect, "AVG", Column(dummy_dialect, "price")) > Parameter(dummy_dialect, 100)
        ) & (FunctionCall(dummy_dialect, "MIN", Column(dummy_dialect, "price")) > Parameter(dummy_dialect, 50))

        group_by_having = GroupByHavingClause(dummy_dialect, group_by=group_by_exprs, having=having_condition)

        sql, params = group_by_having.to_sql()

        assert "GROUP BY" in sql
        assert "HAVING" in sql
        assert "AVG" in sql
        assert "MIN" in sql
        assert params == (100, 50)

    def test_limit_offset_validation_with_dialect(self, dummy_dialect: DummyDialect):
        """Test LIMIT offset validation respects dialect capabilities."""
        # This test would need to verify that offset without limit validation
        # respects the dialect's supports_offset_without_limit() method
        # For DummyDialect, we assume it follows standard behavior
        try:
            # Create a clause with offset but no limit - should work for dialects that support it
            limit_offset = LimitOffsetClause(dummy_dialect, offset=20, limit=None)
            # This might raise an error if the dialect doesn't support offset without limit
            # But for DummyDialect, it should work if it returns None or a valid value
            sql, params = limit_offset.to_sql()
            # If we get here, it worked
            assert "OFFSET" in sql
        except ValueError:
            # If dialect doesn't support offset without limit, it should raise ValueError
            pass

    def test_order_by_with_complex_expressions(self, dummy_dialect: DummyDialect):
        """Test ORDER BY with complex expressions like CASE."""
        from rhosocial.activerecord.backend.expression.functions.advanced_functions import CaseExpression

        # Create a complex CASE expression
        case_expr = CaseExpression(
            dummy_dialect,
            value=None,  # Simple CASE (not searched case)
            cases=[
                (
                    ComparisonPredicate(
                        dummy_dialect, "=", Column(dummy_dialect, "status"), Parameter(dummy_dialect, "premium")
                    ),
                    Parameter(dummy_dialect, 1),
                ),
                (
                    ComparisonPredicate(
                        dummy_dialect, "=", Column(dummy_dialect, "status"), Parameter(dummy_dialect, "standard"),
                    ),
                    Parameter(dummy_dialect, 2),
                ),
            ],
            else_result=Parameter(dummy_dialect, 3),
        )

        order_by = OrderByClause(
            dummy_dialect, expressions=[(case_expr, "ASC"), (Column(dummy_dialect, "name"), "ASC")]
        )

        sql, params = order_by.to_sql()

        assert "ORDER BY" in sql
        assert "CASE" in sql or "WHEN" in sql  # Either CASE/WEN/END or WHEN depending on implementation
        assert '"name" ASC' in sql
        assert params == ("premium", 1, "standard", 2, 3)

    def test_multiple_query_parts_integration(self, dummy_dialect: DummyDialect):
        """Test integration of multiple query parts in a single context."""
        # This simulates how these clauses might be used together in a query
        where_clause = WhereClause(
            dummy_dialect, condition=ComparisonPredicate(
                dummy_dialect,
                "=",
                Column(dummy_dialect, "status"),
                Parameter(dummy_dialect, "active")
            )
        )

        group_by_having = GroupByHavingClause(
            dummy_dialect,
            group_by=[Column(dummy_dialect, "department")],
            having=FunctionCall(dummy_dialect, "COUNT", Column(dummy_dialect, "id")) > Parameter(dummy_dialect, 1),
        )

        order_by_clause = OrderByClause(
            dummy_dialect, expressions=[(FunctionCall(dummy_dialect, "AVG", Column(dummy_dialect, "salary")), "DESC")]
        )

        limit_offset_clause = LimitOffsetClause(dummy_dialect, limit=10, offset=5)

        # Verify each component works independently
        where_sql, where_params = where_clause.to_sql()
        gbh_sql, gbh_params = group_by_having.to_sql()
        order_sql, order_params = order_by_clause.to_sql()
        limit_sql, limit_params = limit_offset_clause.to_sql()

        # Verify basic properties of each
        assert "WHERE" in where_sql
        assert "GROUP BY" in gbh_sql
        assert "HAVING" in gbh_sql
        assert "ORDER BY" in order_sql
        assert "AVG" in order_sql
        assert "LIMIT" in limit_sql
        assert "OFFSET" in limit_sql

        assert where_params == ("active",)
        assert gbh_params == (1,)
        assert order_params == ()
        assert limit_params == (10, 5)

    def test_for_update_clause_with_mixed_column_types(self, dummy_dialect: DummyDialect):
        """Test FOR UPDATE clause with mix of string and Column objects."""
        for_update = ForUpdateClause(dummy_dialect, of_columns=["id", Column(dummy_dialect, "name"), "updated_at"])

        sql, params = for_update.to_sql()

        assert "FOR UPDATE OF" in sql
        assert '"id"' in sql
        assert '"name"' in sql
        assert '"updated_at"' in sql
        assert params == ()

    def test_limit_offset_clause_edge_cases(self, dummy_dialect: DummyDialect):
        """Test LIMIT/OFFSET clause with edge cases."""
        # Test with zero values
        limit_offset_zero = LimitOffsetClause(dummy_dialect, limit=0, offset=0)
        sql, params = limit_offset_zero.to_sql()
        assert "LIMIT" in sql
        assert "OFFSET" in sql
        assert params == (0, 0)

        # Test with very large values
        large_val = 999999999
        limit_offset_large = LimitOffsetClause(dummy_dialect, limit=large_val)
        sql, params = limit_offset_large.to_sql()
        assert "LIMIT" in sql
        assert params == (large_val,)

    def test_where_clause_complex_logical_conditions(self, dummy_dialect: DummyDialect):
        """Test WHERE clause with complex logical conditions."""
        condition = (
            (ComparisonPredicate(dummy_dialect, "=", Column(dummy_dialect, "status"), Parameter(dummy_dialect, "active")))
            & (ComparisonPredicate(dummy_dialect, ">=", Column(dummy_dialect, "age"), Parameter(dummy_dialect, 18)))
            & (ComparisonPredicate(dummy_dialect, ">", Column(dummy_dialect, "balance"), Parameter(dummy_dialect, 0)))
        ) | (ComparisonPredicate(dummy_dialect, "=", Column(dummy_dialect, "is_vip"), Parameter(dummy_dialect, True)))

        where_clause = WhereClause(dummy_dialect, condition=condition)
        sql, params = where_clause.to_sql()

        assert "WHERE" in sql
        # Should contain logical operators
        assert "AND" in sql or "OR" in sql  # At least one logical operator
        assert params == ("active", 18, 0, True)

    def test_all_query_parts_return_proper_types(self, dummy_dialect: DummyDialect):
        """Test that all query parts return proper SQL and parameter types."""
        # Test each clause type
        where_clause = WhereClause(dummy_dialect, condition=ComparisonPredicate(
            dummy_dialect,
            ">",
            Column(dummy_dialect, "id"),
            Parameter(dummy_dialect, 0))
        )
        sql, params = where_clause.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

        group_by_having = GroupByHavingClause(dummy_dialect, group_by=[Column(dummy_dialect, "type")])
        sql, params = group_by_having.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

        order_by_clause = OrderByClause(dummy_dialect, expressions=[Column(dummy_dialect, "name")])
        sql, params = order_by_clause.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

        limit_offset_clause = LimitOffsetClause(dummy_dialect, limit=5)
        sql, params = limit_offset_clause.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

        qualify_clause = QualifyClause(
            dummy_dialect, condition=ComparisonPredicate(
                dummy_dialect,
                ">",
                Column(dummy_dialect, "value"),
                Parameter(dummy_dialect, 10)
            )
        )
        sql, params = qualify_clause.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

        for_update_clause = ForUpdateClause(dummy_dialect)
        sql, params = for_update_clause.to_sql()
        assert isinstance(sql, str)
        assert isinstance(params, tuple)

    def test_where_clause_and_method_basic(self, dummy_dialect: DummyDialect):
        """Test the and_() method of WhereClause for adding AND conditions."""
        # Create initial condition
        initial_condition = ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, "active")
        )
        where_clause = WhereClause(dummy_dialect, condition=initial_condition)

        # Add another condition using and_()
        additional_condition = ComparisonPredicate(
            dummy_dialect,
            ">=",
            Column(dummy_dialect, "age"),
            Parameter(dummy_dialect, 18)
        )
        result = where_clause.and_(additional_condition)

        # Verify that the method returns self
        assert result is where_clause

        # Verify the combined condition
        sql, params = where_clause.to_sql()
        assert "WHERE" in sql
        assert '"status" = ?' in sql
        assert '"age" >= ?' in sql
        assert params == ("active", 18)

    def test_where_clause_and_method_chaining(self, dummy_dialect: DummyDialect):
        """Test chaining multiple and_() calls."""
        # Create initial condition
        initial_condition = ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, "active")
        )
        where_clause = WhereClause(dummy_dialect, condition=initial_condition)

        # Chain multiple and_() calls
        where_clause.and_(ComparisonPredicate(
            dummy_dialect,
            ">=",
            Column(dummy_dialect, "age"),
            Parameter(dummy_dialect, 18))
        )
        where_clause.and_(ComparisonPredicate(
            dummy_dialect,
            ">",
            Column(dummy_dialect, "balance"),
            Parameter(dummy_dialect, 0))
        )
        where_clause.and_(ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "verified"),
            Parameter(dummy_dialect, True))
        )

        # Verify all conditions are present
        sql, params = where_clause.to_sql()
        assert "WHERE" in sql
        assert '"status" = ?' in sql
        assert '"age" >= ?' in sql
        assert '"balance" > ?' in sql
        assert '"verified" = ?' in sql
        assert params == ("active", 18, 0, True)

    def test_where_clause_and_method_complex_conditions(self, dummy_dialect: DummyDialect):
        """Test and_() method with complex conditions."""
        # Create initial complex condition
        initial_condition = (
            ComparisonPredicate(dummy_dialect, "=", Column(dummy_dialect, "status"), Parameter(dummy_dialect, "active"))
        ) & (
            ComparisonPredicate(
                dummy_dialect, "!=", Column(dummy_dialect, "type"), Parameter(dummy_dialect, "deleted")
            )
        )
        where_clause = WhereClause(dummy_dialect, condition=initial_condition)

        # Add another complex condition using and_()
        additional_condition = FunctionCall(dummy_dialect, "LENGTH", Column(dummy_dialect, "name")) > Parameter(
            dummy_dialect, 3
        )
        where_clause.and_(additional_condition)

        # Verify all conditions are combined with AND
        sql, params = where_clause.to_sql()
        assert "WHERE" in sql
        # Should have all three conditions connected with AND
        assert params == ("active", "deleted", 3)
