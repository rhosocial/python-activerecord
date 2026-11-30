# tests/rhosocial/activerecord_test/feature/backend/dummy/statements/test_statements_update.py
import pytest

from rhosocial.activerecord.backend.expression import (
    BinaryExpression,
    Column,
    ComparisonPredicate,
    JoinClause,
    LogicalPredicate,
    NumericColumn,
    Parameter,
    QueryStatement,
    ReturningClause,
    StringColumn,
    UpdateStatement,
)
from rhosocial.activerecord.backend.expression.functions import current_timestamp
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts.query_parts import WhereClause
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class TestUpdateStatements:
    """Tests for the refactored UPDATE statement expressions."""

    def test_update_empty_assignments_raises_error(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement raises ValueError for empty assignments."""
        with pytest.raises(
            ValueError, match="Assignments cannot be empty for an UPDATE statement."
        ):
            UpdateStatement(dummy_dialect, table=Table(dummy_dialect, "users"), assignments={})

    @pytest.mark.parametrize(
        "table_param, assignments_param, where_param, returning_param, expected_sql, expected_params, test_id",
        [
            pytest.param(
                Table(None, "users"),
                {"name": Parameter(None, "Jane Doe")},
                None,
                None,
                'UPDATE "users" SET "name" = ?',
                ("Jane Doe",),
                "basic_update_str_table",
                id="basic_update_str_table",
            ),
            pytest.param(
                Table(None, "products"),
                {"price": Parameter(None, 19.99)},
                None,
                None,
                'UPDATE "products" SET "price" = ?',
                (19.99,),
                "basic_update_table_expr",
                id="basic_update_table_expr",
            ),
            pytest.param(
                Table(None, "orders"),
                {"status": Parameter(None, "shipped"), "updated_at": current_timestamp(None)},
                ComparisonPredicate(None, "=", Column(None, "id"), Parameter(None, 1)),
                None,
                'UPDATE "orders" SET "status" = ?, "updated_at" = CURRENT_TIMESTAMP WHERE "id" = ?',
                ("shipped", 1),
                "update_with_where",
                id="update_with_where",
            ),
            pytest.param(
                Table(None, "items"),
                {
                    "quantity": BinaryExpression(
                        None, "+", Column(None, "quantity"), Parameter(None, 1)
                    )
                },
                None,
                [Column(None, "id"), Column(None, "quantity")],
                'UPDATE "items" SET "quantity" = "quantity" + ? RETURNING "id", "quantity"',
                (1,),
                "update_with_returning",
                id="update_with_returning",
            ),
            # pytest.param(  # Commented out because it uses old-style parameters in QueryStatement
            #     "accounts",
            #     {"balance": Column(None, "balance") + Parameter(None, 100)},
            #     Column(None, "user_id") == QueryStatement(None, select=[Column(None, "id")], from_="users", where=Column(None, "name") == Parameter(None, "Alice")),  # noqa: E501
            #     None,
            #     'UPDATE "accounts" SET "balance" = "balance" + ? WHERE "user_id" = (SELECT "id" FROM "users" WHERE "name" = ?)',  # noqa: E501
            #     (100, "Alice"),
            #     "update_with_subquery_assignment_and_where",
            #     id="update_with_subquery_assignment_and_where"
            # ),
        ],
    )
    def test_update_expression_combinations(
        self,
        dummy_dialect: DummyDialect,
        table_param,
        assignments_param,
        where_param,
        returning_param,
        expected_sql,
        expected_params,
        test_id,
    ):
        """Tests various combinations for the UPDATE statement."""

        # Helper function to recursively set dialect for BaseExpression objects.
        # This is needed because test parameters might initialize expressions with None dialect,
        # and we need to propagate the dummy_dialect before to_sql() is called.
        def set_dialect_recursive(expr, dialect):
            from rhosocial.activerecord.backend.expression import bases  # Import needed classes

            # Only process BaseExpression instances
            if not isinstance(expr, bases.BaseExpression):
                return

            expr._dialect = dialect

            # Recursively set dialect for nested expressions.
            if hasattr(expr, "args") and isinstance(expr.args, list):
                for arg in expr.args:
                    set_dialect_recursive(arg, dialect)
            if hasattr(expr, "elements") and isinstance(expr.elements, list):
                for elem in expr.elements:
                    set_dialect_recursive(elem, dialect)
            if hasattr(expr, "left"):
                set_dialect_recursive(expr.left, dialect)
            if hasattr(expr, "right"):
                set_dialect_recursive(expr.right, dialect)
            if hasattr(expr, "expr"):  # For predicates
                set_dialect_recursive(expr.expr, dialect)
            if hasattr(expr, "value") and isinstance(
                expr.value, bases.BaseExpression
            ):  # For Parameter, if value is an expression
                set_dialect_recursive(expr.value, dialect)
            if hasattr(expr, "subquery"):  # For QueryStatement in from_ or assignments
                set_dialect_recursive(expr.subquery, dialect)
            if isinstance(expr, NamedRelationRef):
                # A row source renders through the object it points at,
                # and that object needs the dialect as much as the source.
                set_dialect_recursive(expr.relation, dialect)
            if isinstance(expr, QueryStatement):  # For QueryStatement itself
                for s_elem in expr.select:
                    set_dialect_recursive(s_elem, dialect)
                if expr.from_:
                    if isinstance(expr.from_, list):
                        for f_item in expr.from_:
                            if isinstance(
                                f_item, bases.BaseExpression
                            ):  # Only recurse if it's an expression
                                set_dialect_recursive(f_item, dialect)
                    elif isinstance(
                        expr.from_, bases.BaseExpression
                    ):  # Only recurse if it's an expression
                        set_dialect_recursive(expr.from_, dialect)
                set_dialect_recursive(expr.where, dialect)

            if isinstance(expr, LogicalPredicate) and (expr.op == "AND" or expr.op == "OR"):
                set_dialect_recursive(expr.left, dialect)
                set_dialect_recursive(expr.right, dialect)

        # Apply dialect recursively to all expressions in assignments
        dialect_assignments = {}
        for col, expr in assignments_param.items():
            set_dialect_recursive(expr, dummy_dialect)
            dialect_assignments[col] = expr

        # Apply dialect recursively to the table_param
        dialect_table_param = table_param
        if isinstance(dialect_table_param, Table):
            set_dialect_recursive(dialect_table_param, dummy_dialect)

        # Apply dialect recursively to where_param
        dialect_where_param = where_param
        set_dialect_recursive(dialect_where_param, dummy_dialect)

        # Create where_clause if where_param is provided
        where_clause_param = None
        if dialect_where_param is not None:
            where_clause_param = WhereClause(dummy_dialect, condition=dialect_where_param)

        # Apply dialect recursively to returning_param
        dialect_returning_param = None
        if returning_param:
            for item in returning_param:
                set_dialect_recursive(item, dummy_dialect)
            dialect_returning_param = ReturningClause(dummy_dialect, expressions=returning_param)

        update_expr = UpdateStatement(
            dummy_dialect,
            table=dialect_table_param,
            assignments=dialect_assignments,
            where=where_clause_param,
            returning=dialect_returning_param,
        )
        sql, params = update_expr.to_sql()
        assert sql == expected_sql
        assert params == expected_params

    # region FROM Clause Tests
    @pytest.mark.parametrize(
        "from_param, assignments_to_use, where_to_use, expected_from_sql, expected_sql_template, expected_params, test_id",  # noqa: E501
        [
            pytest.param(
                NamedRelationRef(None, Table(None, "logs"), alias="l"),
                {"last_login": Column(None, "login_time", "l")},
                ComparisonPredicate(
                    None, "=", Column(None, "id", "users"), Column(None, "user_id", "l")
                ),
                'FROM "logs" AS "l"',
                'UPDATE "users" SET "last_login" = "l"."login_time" %s WHERE "users"."id" = "l"."user_id"',
                (),  # No extra params, all from expressions
                "from_table_expr",
                id="from_table_expr",
            ),
            pytest.param(
                QueryStatement(
                    None,
                    select=[Column(None, "id", "s"), Column(None, "status_val", "s")],
                    from_=NamedRelationRef(None, Table(None, "sub_users"), alias="s"),
                ),
                {"status": Column(None, "status_val", "s")},
                ComparisonPredicate(
                    None, "=", Column(None, "id", "users"), Column(None, "id", "s")
                ),
                'FROM (SELECT "s"."id", "s"."status_val" FROM "sub_users" AS "s")',
                'UPDATE "users" SET "status" = "s"."status_val" %s WHERE "users"."id" = "s"."id"',
                (),
                "from_subquery",
                id="from_subquery",
            ),
            pytest.param(
                [
                    NamedRelationRef(None, Table(None, "logs"), alias="l"),
                    NamedRelationRef(None, Table(None, "actions"), alias="a"),
                ],
                {"activity_count": Column(None, "count", "a")},
                (
                    ComparisonPredicate(
                        None, "=", Column(None, "id", "users"), Column(None, "user_id", "l")
                    )
                )
                & (
                    ComparisonPredicate(
                        None, "=", Column(None, "action_id", "l"), Column(None, "id", "a")
                    )
                ),
                'FROM "logs" AS "l", "actions" AS "a"',
                'UPDATE "users" SET "activity_count" = "a"."count" %s WHERE "users"."id" = "l"."user_id" AND "l"."action_id" = "a"."id"',  # noqa: E501
                (),
                "from_list_of_tables",
                id="from_list_of_tables",
            ),
            pytest.param(
                JoinClause(
                    None,
                    NamedRelationRef(None, Table(None, "user_data"), alias="ud"),
                    NamedRelationRef(None, Table(None, "users"), alias="u"),
                    condition=ComparisonPredicate(
                        None, "=", Column(None, "user_id", "ud"), Column(None, "id", "u")
                    ),
                ),
                {"value": Parameter(None, 123)},
                ComparisonPredicate(
                    None,
                    "=",
                    Column(None, "id", "ud"),
                    Column(None, "id", "u"),
                ),  # Example WHERE, effectively part of JOIN
                'FROM "user_data" AS "ud" JOIN "users" AS "u" ON "ud"."user_id" = "u"."id"',
                'UPDATE "user_data" SET "value" = ? %s WHERE "ud"."id" = "u"."id"',
                (123,),
                "from_join_expr",
                id="from_join_expr",
            ),
            pytest.param(
                "logs_table",  # A bare name is a legal FROM source
                {"status": Parameter(None, "active")},
                ComparisonPredicate(None, "=", Column(None, "user_id"), Parameter(None, 1)),
                'FROM "logs_table"',
                'UPDATE "users" SET "status" = ? %s WHERE "user_id" = ?',
                ("active", 1),
                "from_string_table_name",
                id="from_string_table_name",
            ),
        ],
    )
    def test_update_with_from_clause(
        self,
        dummy_dialect: DummyDialect,
        from_param,
        assignments_to_use,
        where_to_use,
        expected_from_sql,
        expected_sql_template,
        expected_params,
        test_id,
    ):
        """Tests UPDATE statement with a FROM clause."""

        # Helper function to recursively set dialect for BaseExpression objects.
        # This is needed because test parameters might initialize expressions with None dialect,
        # and we need to propagate the dummy_dialect before to_sql() is called.
        # This is a general recursive dialect setter, similar to the one in test_statements_insert.py
        def set_dialect_recursive(expr, dialect):
            from rhosocial.activerecord.backend.expression import bases  # Import needed classes

            # Only process BaseExpression instances
            if not isinstance(expr, bases.BaseExpression):
                # If it's a list, recurse into elements
                if isinstance(expr, list):
                    for item in expr:
                        set_dialect_recursive(item, dialect)
                return

            expr._dialect = dialect

            # Recursively set dialect for nested expressions.
            if hasattr(expr, "args") and isinstance(expr.args, list):
                for arg in expr.args:
                    set_dialect_recursive(arg, dialect)
            if hasattr(expr, "elements") and isinstance(expr.elements, list):
                for elem in expr.elements:
                    set_dialect_recursive(elem, dialect)
            if hasattr(expr, "left"):
                set_dialect_recursive(expr.left, dialect)
            if hasattr(expr, "right"):
                set_dialect_recursive(expr.right, dialect)
            if hasattr(expr, "expr"):  # For predicates
                set_dialect_recursive(expr.expr, dialect)
            if hasattr(expr, "value") and isinstance(
                expr.value, bases.BaseExpression
            ):  # For Parameter, if value is an expression
                set_dialect_recursive(expr.value, dialect)
            if hasattr(expr, "subquery"):  # For QueryStatement in from_ or assignments
                set_dialect_recursive(expr.subquery, dialect)
            if isinstance(expr, NamedRelationRef):
                # A row source renders through the object it points at,
                # and that object needs the dialect as much as the source.
                set_dialect_recursive(expr.relation, dialect)
            if isinstance(expr, QueryStatement):  # For QueryStatement itself
                for s_elem in expr.select:
                    set_dialect_recursive(s_elem, dialect)
                if expr.from_:
                    if isinstance(expr.from_, list):
                        for f_item in expr.from_:
                            set_dialect_recursive(f_item, dialect)
                    else:
                        set_dialect_recursive(expr.from_, dialect)
                set_dialect_recursive(expr.where, dialect)

            # Specific for JoinClause
            if isinstance(expr, JoinClause):
                set_dialect_recursive(expr.left_table, dialect)
                set_dialect_recursive(expr.right_table, dialect)
                set_dialect_recursive(expr.condition, dialect)

            if isinstance(expr, LogicalPredicate):  # LogicalPredicate has 'operands'
                for pred in expr.operands:
                    set_dialect_recursive(pred, dialect)

        # Apply dialect recursively to from_param
        dialect_from_param = from_param
        set_dialect_recursive(dialect_from_param, dummy_dialect)

        # Apply dialect recursively to assignments
        dialect_assignments = {}
        for col, expr in assignments_to_use.items():
            set_dialect_recursive(expr, dummy_dialect)
            dialect_assignments[col] = expr

        # Apply dialect recursively to where_to_use
        dialect_where_to_use = where_to_use
        set_dialect_recursive(dialect_where_to_use, dummy_dialect)

        # Create where_clause if we have a where condition
        where_clause_param = None
        if dialect_where_to_use is not None:
            from rhosocial.activerecord.backend.expression.query_parts.query_parts import (
                WhereClause,
            )

            where_clause_param = WhereClause(dummy_dialect, condition=dialect_where_to_use)

        update_expr = UpdateStatement(
            dummy_dialect,
            # The UPDATE names the relation it writes to, so the target is an object.
            table=(
                Table(dummy_dialect, "user_data")
                if test_id == "from_join_expr"
                else Table(dummy_dialect, "users")
            ),
            assignments=dialect_assignments,
            from_=dialect_from_param,
            where=where_clause_param,
        )
        sql, params = update_expr.to_sql()

        # Manually construct the expected SQL to include the FROM clause
        # The expected_sql_template includes a %s placeholder for the FROM clause
        assert sql == expected_sql_template % (expected_from_sql,)
        assert params == expected_params

    # endregion FROM Clause Tests

    def test_update_from_unsupported_source_type_raises_type_error(
        self, dummy_dialect: DummyDialect
    ):
        """Tests that UpdateStatement raises TypeError for unsupported FROM source types."""
        unsupported_source = 123  # An integer, not a string or BaseExpression

        assignments = {"name": Parameter(dummy_dialect, "New Name")}
        where = ComparisonPredicate(
            dummy_dialect, "=", Column(dummy_dialect, "id"), Parameter(dummy_dialect, 1)
        )

        with pytest.raises(TypeError, match=r"Unsupported FROM source type: <class 'int'>"):
            update_expr = UpdateStatement(
                dummy_dialect,
                table=Table(dummy_dialect, "users"),
                assignments=assignments,
                from_=unsupported_source,
                where=where,
            )
            update_expr.to_sql()

    def test_update_expression_without_where_clause(self, dummy_dialect: DummyDialect):
        """Test UpdateStatement with no WHERE clause to cover the else branch where where=None."""

        # Create an UpdateStatement without a WHERE clause
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"status": Parameter(dummy_dialect, "updated")},  # No where clause provided
        )
        sql, params = update_expr.to_sql()

        # Should generate a basic UPDATE statement without WHERE
        assert sql == 'UPDATE "users" SET "status" = ?'
        assert params == ("updated",)

    def test_update_expression_with_where_clause_object(self, dummy_dialect: DummyDialect):
        """Test UpdateStatement with a WhereClause object to cover the isinstance(where, WhereClause) branch."""
        from rhosocial.activerecord.backend.expression.query_parts.query_parts import WhereClause

        # Create a WhereClause object using comparison operator
        where_clause_obj = WhereClause(
            dummy_dialect,
            condition=ComparisonPredicate(
                dummy_dialect,
                "=",
                Column(dummy_dialect, "status"),
                Parameter(dummy_dialect, "active"),
            ),
        )

        # Create an UpdateStatement with the WhereClause object
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"last_updated": Parameter(dummy_dialect, "2023-01-01")},
            where=where_clause_obj,  # Pass WhereClause object directly
        )
        sql, params = update_expr.to_sql()

        # Should generate an UPDATE statement with WHERE clause
        assert 'UPDATE "users" SET "last_updated" = ? WHERE "status" = ?' == sql
        assert params == ("2023-01-01", "active")

    @pytest.mark.parametrize(
        "op, pattern, expected_sql_part",
        [
            ("LIKE", "John%", '"name" LIKE ?'),
            ("ILIKE", "JOHN%", '"name" ILIKE ?'),  # Case-insensitive like
            ("LIKE", "%admin%", '"name" LIKE ?'),  # Contains pattern
        ],
    )
    def test_update_with_like_condition(
        self, dummy_dialect: DummyDialect, op, pattern, expected_sql_part
    ):
        """Tests UPDATE with LIKE/ILIKE conditions."""
        name_col = StringColumn(dummy_dialect, "name")
        if op == "LIKE":
            like_condition = name_col.like(pattern)
        elif op == "ILIKE":
            like_condition = name_col.ilike(pattern)
        else:
            raise ValueError(f"Unsupported LIKE operation: {op}")

        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"status": Parameter(dummy_dialect, "active")},
            where=WhereClause(dummy_dialect, condition=like_condition),
        )
        sql, params = update_expr.to_sql()

        expected_sql = f'UPDATE "users" SET "status" = ? WHERE {expected_sql_part}'
        assert sql == expected_sql
        assert params == ("active", pattern)

    def test_update_with_combined_like_and_other_conditions(self, dummy_dialect: DummyDialect):
        """Tests UPDATE with LIKE condition combined with other conditions."""
        name_col = StringColumn(dummy_dialect, "name")
        age_col = NumericColumn(dummy_dialect, "age")

        # Combine LIKE with comparison condition
        like_condition = name_col.like("John%")
        age_condition = age_col > Parameter(dummy_dialect, 18)
        combined_condition = like_condition & age_condition

        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"last_updated": Parameter(dummy_dialect, "2023-01-01")},
            where=WhereClause(dummy_dialect, condition=combined_condition),
        )
        sql, params = update_expr.to_sql()

        assert 'UPDATE "users" SET "last_updated" = ? WHERE' in sql
        assert "LIKE ?" in sql
        assert "> ?" in sql
        assert params == ("2023-01-01", "John%", 18)

    # --- Validation failure tests ---
    # Note: table parameter is automatically converted in the constructor,
    # so we don't validate its type in the expression validation.

    def test_update_expression_invalid_assignments_type(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement raises TypeError for invalid assignments parameter type."""
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )
        # Manually assign invalid type to trigger validation error
        update_expr.assignments = "invalid"  # Invalid type - should be dict

        with pytest.raises(TypeError, match=r"assignments must be dict, got <class 'str'>"):
            update_expr.validate(strict=True)

    def test_update_expression_invalid_from_type(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement raises TypeError for invalid from_ parameter type."""
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )
        # Manually assign invalid type to trigger validation error
        update_expr.from_ = 456  # Invalid type

        with pytest.raises(
            TypeError,
            match=r"from_ must be one of: str, NamedRelationRef, Subquery, SetOperation, JoinClause, list, ValuesExpression, TableFunctionExpression, LateralExpression, got <class 'int'>",  # noqa: E501
        ):
            update_expr.validate(strict=True)

    def test_update_expression_invalid_where_type(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement raises TypeError for invalid where parameter type."""
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )
        # Manually assign invalid type to trigger validation error
        update_expr.where = 789  # Invalid type - should be WhereClause or SQLPredicate

        with pytest.raises(
            TypeError, match=r"where must be WhereClause or SQLPredicate, got <class 'int'>"
        ):
            update_expr.validate(strict=True)

    def test_update_expression_invalid_returning_type(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement raises TypeError for invalid returning parameter type."""
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )
        # Manually assign invalid type to trigger validation error
        update_expr.returning = 999  # Invalid type - should be ReturningClause

        with pytest.raises(
            TypeError, match=r"returning must be ReturningClause, got <class 'int'>"
        ):
            update_expr.validate(strict=True)

    def test_update_expression_validate_with_strict_false(self, dummy_dialect: DummyDialect):
        """Tests that UpdateStatement.validate with strict=False skips validation."""
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )
        # Manually assign invalid type that would normally cause an error
        update_expr.where = 999  # Invalid type - should be WhereClause or SQLPredicate

        # With strict=False, validation should pass without raising an error
        update_expr.validate(strict=False)  # Should not raise any exception

        # Also test with valid parameters and strict=False
        update_expr_valid = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "products"),
            assignments={"price": Parameter(dummy_dialect, 19.99)},
            where=StringColumn(dummy_dialect, "status") == Parameter(dummy_dialect, "active"),
        )
        update_expr_valid.validate(strict=False)  # Should not raise any exception
        assert True  # Just to ensure the test passes

    def test_update_expression_from_complex_type_validation_branches(
        self, dummy_dialect: DummyDialect
    ):
        """Tests UpdateStatement.from_ parameter validation to cover all branches in the validate method.

        This test covers the complex validation logic in UpdateStatement.validate() where:
        1. self.from_ is not None
        2. not isinstance(self.from_, valid_types) and not isinstance(self.from_, list) is True
        3. The type name check 'from_type_name not in valid_type_names' occurs
        """
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )

        # Create a mock object that is not in valid_types, not a list, and has a type name not in valid_type_names
        class MockInvalidType:
            pass

        # This should trigger the complex validation branch:
        # - self.from_ is not None (True)
        # - not isinstance(self.from_, valid_types) (True, since MockInvalidType is not str/NamedRelationRef/Subquery)
        # - not isinstance(self.from_, list) (True, since MockInvalidType is not list)
        # - from_type_name not in valid_type_names (True, since "MockInvalidType" is not in the list)
        update_expr.from_ = MockInvalidType()

        with pytest.raises(
            TypeError,
            match=r"from_ must be one of: str, NamedRelationRef, Subquery, SetOperation, JoinClause, list, ValuesExpression, TableFunctionExpression, LateralExpression, got <class '.*MockInvalidType'>",  # noqa: E501
        ):
            update_expr.validate(strict=True)

    def test_update_expression_from_valid_complex_type_validation(
        self, dummy_dialect: DummyDialect
    ):
        """Tests UpdateStatement.from_ parameter validation for valid complex types.

        This test covers the case where:
        1. self.from_ is not None
        2. not isinstance(self.from_, valid_types) and not isinstance(self.from_, list) is True
        3. The type name check 'from_type_name not in valid_type_names' is False (type name IS in the list)
        """
        # Create an update expression with valid parameters
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )

        # Create a mock SetOperation-like class that has a name in valid_type_names
        class SetOperation:
            pass

        # This should not raise an error because the type name "SetOperation" is in valid_type_names
        update_expr.from_ = SetOperation()

        # This should pass validation since the type name is in the valid list
        update_expr.validate(strict=True)  # Should not raise any exception

    def test_update_expression_from_none_validation(self, dummy_dialect: DummyDialect):
        """Tests UpdateStatement.from_ parameter validation when from_ is None.

        This covers the case where:
        1. self.from_ is None (outer condition is False, so inner validation is skipped)
        """
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
            from_=None,  # Set from_ to None
        )

        # This should pass validation since from_ is None, so the complex validation is skipped
        update_expr.validate(strict=True)  # Should not raise any exception

    def test_update_expression_from_valid_type_validation(self, dummy_dialect: DummyDialect):
        """Tests UpdateStatement.from_ parameter validation with valid types.

        This covers the case where:
        1. self.from_ is not None
        2. isinstance(self.from_, valid_types) is True (so AND expression short-circuits)
        """
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )

        # Change from_ to a valid type (str)
        update_expr.from_ = "valid_table_name"

        # This should pass validation since it's a valid type, so the complex validation is skipped
        update_expr.validate(strict=True)  # Should not raise any exception

    def test_update_expression_from_list_validation(self, dummy_dialect: DummyDialect):
        """Tests UpdateStatement.from_ parameter validation with list type.

        This covers the case where:
        1. self.from_ is not None
        2. isinstance(self.from_, valid_types) is False AND isinstance(self.from_, list) is True
        """
        update_expr = UpdateStatement(
            dummy_dialect,
            table=Table(dummy_dialect, "users"),
            assignments={"name": Parameter(dummy_dialect, "test")},
        )

        # Change from_ to a list (which is valid)
        update_expr.from_ = [
            NamedRelationRef(dummy_dialect, Table(dummy_dialect, "table1")),
            NamedRelationRef(dummy_dialect, Table(dummy_dialect, "table2")),
        ]

        # This should pass validation since it's a list, so the complex validation is skipped
        update_expr.validate(strict=True)  # Should not raise any exception
