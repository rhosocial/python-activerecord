# tests/rhosocial/activerecord_test/feature/backend/dummy/statements/test_statements_insert.py
import pytest

from rhosocial.activerecord.backend.expression import (
    ArithmeticOperation,
    Column,
    ComparisonPredicate,
    DefaultValuesSource,
    InsertStatement,
    OnConflictClause,
    Parameter,
    QueryStatement,
    ReturningClause,
    SelectSource,
    ValuesSource,
)
from rhosocial.activerecord.backend.expression.functions import current_timestamp, lower
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts.query_parts import WhereClause
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class TestInsertStatements:
    """Tests for the refactored INSERT statement expressions."""

    def test_insert_data_source_dialect_property(self, dummy_dialect: DummyDialect):
        """Tests that InsertDataSource.dialect returns the correct dialect."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "John Doe")]])
        assert source.dialect is dummy_dialect

    def test_values_source_init_error_empty_values_list(self, dummy_dialect: DummyDialect):
        """Tests ValuesSource __init__ raises ValueError for empty or invalid values_list."""
        with pytest.raises(ValueError, match="'values_list' must be a non-empty list of lists."):
            ValuesSource(dummy_dialect, values_list=[])
        with pytest.raises(ValueError, match="'values_list' must be a non-empty list of lists."):
            ValuesSource(
                dummy_dialect, values_list=[Parameter(dummy_dialect, "invalid")]
            )  # Not a list of lists

    def test_values_source_init_error_row_length_mismatch(self, dummy_dialect: DummyDialect):
        """Tests ValuesSource __init__ raises ValueError for values_list with inconsistent row lengths."""
        with pytest.raises(
            ValueError, match="All rows in 'values_list' must have the same number of columns."
        ):
            ValuesSource(
                dummy_dialect,
                values_list=[
                    [Parameter(dummy_dialect, "col1")],
                    [Parameter(dummy_dialect, "col2"), Parameter(dummy_dialect, "col3")],
                ],
            )

    @pytest.mark.parametrize(
        "conflict_options, error_message",
        [
            pytest.param(
                dict(
                    do_nothing=True, update_assignments={"name": "test_val"}
                ),  # Using a placeholder for Parameter value
                "Cannot specify both 'do_nothing=True' and 'update_assignments' for ON CONFLICT.",
                id="do_nothing_with_update",
            ),
            pytest.param(
                dict(do_nothing=False, update_assignments=None),
                "Must specify either 'do_nothing=True' or 'update_assignments' for ON CONFLICT.",
                id="no_action_specified",
            ),
        ],
    )
    def test_on_conflict_clause_init_errors(
        self, dummy_dialect: DummyDialect, conflict_options, error_message
    ):
        """Tests validation errors in OnConflictClause.__init__."""
        # The Parameter needs a dialect, so we assign it here if present
        if conflict_options.get("update_assignments"):
            # Create Parameter objects for assignment values using the dialect
            conflict_options["update_assignments"] = {
                k: Parameter(dummy_dialect, v)
                for k, v in conflict_options["update_assignments"].items()
            }

        with pytest.raises(ValueError, match=error_message):
            OnConflictClause(dummy_dialect, conflict_target=["id"], **conflict_options)

    # The original test for InsertStatement validation:
    # This test (test_insert_validation_error_on_conflict_with_default_values)
    # correctly triggers the first validation branch in InsertStatement.__init__:
    # "if isinstance(source, DefaultValuesSource) and (columns or on_conflict):"
    # The second validation branch remains unreachable with current InsertDataSource hierarchy.

    @pytest.mark.parametrize(
        "into_param, columns_param, returning_param, on_conflict_param, num_rows, expected_sql, expected_params",
        [
            # --- Single row inserts ---
            # Basic insert with str table, columns, no returning, no conflict
            pytest.param(
                Table(None, "users"),
                ["name", "email"],
                None,
                None,
                1,
                'INSERT INTO "users" ("name", "email") VALUES (?, ?)',
                ("John Doe", "john@example.com"),
                id="single_row_basic_insert",
            ),
            # Basic insert with NamedRelationRef, columns, no returning, no conflict
            pytest.param(
                Table(None, "products"),
                ["product_name"],
                None,
                None,
                1,
                'INSERT INTO "products" ("product_name") VALUES (?)',
                ("Laptop",),
                id="single_row_table_expr_insert",
            ),
            # Insert with columns=None (valid for ValuesSource)
            pytest.param(
                Table(None, "log_events"),
                None,
                None,
                None,
                1,
                'INSERT INTO "log_events"  VALUES (?)',
                ("event_data",),
                id="single_row_insert_columns_none",
            ),
            # Insert with returning
            pytest.param(
                Table(None, "orders"),
                ["amount"],
                [Column(None, "id")],
                None,
                1,
                'INSERT INTO "orders" ("amount") VALUES (?) RETURNING "id"',
                (100.50,),
                id="single_row_insert_returning",
            ),
            # Insert with on_conflict DO NOTHING
            pytest.param(
                Table(None, "items"),
                ["item_id"],
                None,
                OnConflictClause(None, conflict_target=["item_id"], do_nothing=True),
                1,
                'INSERT INTO "items" ("item_id") VALUES (?) ON CONFLICT ("item_id") DO NOTHING',
                (10,),
                id="single_row_insert_on_conflict_do_nothing",
            ),
            # Insert with on_conflict DO UPDATE
            pytest.param(
                Table(None, "metrics"),
                ["key", "value"],
                None,
                OnConflictClause(
                    None,
                    conflict_target=["key"],
                    update_assignments={"value": Column(None, "value", "excluded")},
                ),
                1,
                'INSERT INTO "metrics" ("key", "value") VALUES (?, ?) ON CONFLICT ("key") DO UPDATE SET "value" = "excluded"."value"',  # noqa: E501
                ("cpu_usage", 85.5),
                id="single_row_insert_on_conflict_do_update",
            ),
            # --- Multi row inserts ---
            # Multi-row with str table, columns, no returning, no conflict
            pytest.param(
                Table(None, "users"),
                ["name", "email"],
                None,
                None,
                2,
                'INSERT INTO "users" ("name", "email") VALUES (?, ?), (?, ?)',
                ("Jane Doe", "jane@example.com", "Peter Pan", "peter@example.com"),
                id="multi_row_basic_insert",
            ),
            # Multi-row with NamedRelationRef, columns, returning
            pytest.param(
                Table(None, "transactions"),
                ["txn_id", "status"],
                [Column(None, "id")],
                None,
                2,
                'INSERT INTO "transactions" ("txn_id", "status") VALUES (?, ?), (?, ?) RETURNING "id"',
                ("TXN001", "success", "TXN002", "pending"),
                id="multi_row_table_expr_insert_returning",
            ),
            # Multi-row with on_conflict DO UPDATE with WHERE
            pytest.param(
                Table(None, "products"),
                ["p_id", "qty"],
                None,
                OnConflictClause(
                    None,
                    conflict_target=["p_id"],
                    update_assignments={
                        "qty": Column(
                            None,
                            "qty",
                            table="excluded",
                            name_need_quote=False,
                            table_need_quote=False,
                        )
                    },
                    update_where=ComparisonPredicate(
                        None,
                        "<",
                        Column(None, "qty", "products"),
                        Column(
                            None,
                            "qty",
                            table="excluded",
                            name_need_quote=False,
                            table_need_quote=False,
                        ),
                    ),
                ),
                2,
                'INSERT INTO "products" ("p_id", "qty") VALUES (?, ?), (?, ?) ON CONFLICT ("p_id") DO UPDATE SET "qty" = excluded.qty WHERE "products"."qty" < excluded.qty',  # noqa: E501
                (1, 5, 2, 10),
                id="multi_row_insert_on_conflict_do_update_where",
            ),
        ],
    )
    def test_insert_with_values_source_combinations(
        self,
        dummy_dialect: DummyDialect,
        into_param,
        columns_param,
        returning_param,
        on_conflict_param,
        num_rows,
        expected_sql,
        expected_params,
    ):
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
            # This covers common patterns in BaseExpression subclasses.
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
            if hasattr(expr, "subquery"):  # For Exists, Subquery
                set_dialect_recursive(expr.subquery, dialect)
            if isinstance(expr, NamedRelationRef):
                # A row source renders through the object it points at,
                # and that object needs the dialect as much as the source.
                set_dialect_recursive(expr.relation, dialect)
            # Specific for OnConflictClause's update_assignments and update_where
            if hasattr(expr, "update_assignments") and isinstance(expr.update_assignments, dict):
                for _k, v in expr.update_assignments.items():
                    set_dialect_recursive(v, dialect)
            if hasattr(expr, "update_where"):
                set_dialect_recursive(expr.update_where, dialect)
            if hasattr(expr, "conflict_target") and isinstance(expr.conflict_target, list):
                for target in expr.conflict_target:
                    if isinstance(target, bases.BaseExpression):
                        set_dialect_recursive(target, dialect)

        # --- Prepare dynamic parameters with dummy_dialect ---
        # into parameter
        if isinstance(into_param, Table):
            into_param._dialect = dummy_dialect

        # columns for VALUES source
        values_data = []
        if num_rows == 1:
            if columns_param == ["name", "email"]:
                values_data = [["John Doe", "john@example.com"]]
            elif columns_param == ["product_name"]:
                values_data = [["Laptop"]]
            elif columns_param == ["amount"]:
                values_data = [[100.50]]
            elif columns_param == ["item_id"]:
                values_data = [[10]]
            elif columns_param == ["key", "value"]:
                values_data = [["cpu_usage", 85.5]]
            elif columns_param is None:
                values_data = [["event_data"]]  # For columns=None case
        elif num_rows == 2:
            if columns_param == ["name", "email"]:
                values_data = [["Jane Doe", "jane@example.com"], ["Peter Pan", "peter@example.com"]]
            elif columns_param == ["txn_id", "status"]:
                values_data = [["TXN001", "success"], ["TXN002", "pending"]]
            elif columns_param == ["p_id", "qty"]:
                values_data = [[1, 5], [2, 10]]

        values_list_expr = []
        for row in values_data:
            values_list_expr.append([Parameter(dummy_dialect, val) for val in row])
        source = ValuesSource(dummy_dialect, values_list=values_list_expr)

        # returning parameter
        returning_expr = None
        if returning_param:
            # Convert list of expressions to ReturningClause
            for item in returning_param:
                set_dialect_recursive(item, dummy_dialect)  # Apply recursively to returning items
            returning_expr = ReturningClause(dummy_dialect, expressions=returning_param)

        # on_conflict parameter
        on_conflict_expr = None
        if on_conflict_param:
            set_dialect_recursive(
                on_conflict_param, dummy_dialect
            )  # Apply recursively to the entire OnConflictClause object
            on_conflict_expr = on_conflict_param  # Assign the updated object

        insert_expr = InsertStatement(
            dummy_dialect,
            into=into_param,
            columns=columns_param,
            source=source,
            on_conflict=on_conflict_expr,
            returning=returning_expr,
        )
        sql, params = insert_expr.to_sql()

        # --- Assertions ---
        # Basic check for table and columns
        if isinstance(into_param, Table):
            assert f'INSERT INTO "{into_param.name}"' in sql
        else:
            assert f'INSERT INTO "{into_param}"' in sql

        # Reintroduce precise checks for column definitions, using regular expressions for robustness.
        import re

        # Get the table name representation in SQL
        if isinstance(into_param, Table):
            # If into_param is a NamedRelationRef, call its to_sql() method to get the string representation.
            table_sql_part = into_param.to_sql()[0]
        else:
            # If into_param is a string, format it as an identifier.
            table_sql_part = dummy_dialect.format_identifier(into_param)

        table_name_pattern_escaped = re.escape(table_sql_part)

        if columns_param:
            # Construct the correct column string (with parentheses)
            formatted_cols = [dummy_dialect.format_identifier(c) for c in columns_param]
            expected_column_str_with_parens = f"({', '.join(formatted_cols)})"
            column_names_pattern_escaped = re.escape(expected_column_str_with_parens)

            # Find the 'INSERT INTO <table_name> (<column_list>)' pattern
            match_pattern = (
                rf"INSERT INTO\s+{table_name_pattern_escaped}\s+{column_names_pattern_escaped}"
            )
            assert (
                re.search(match_pattern, sql) is not None
            ), f"Column definition '{expected_column_str_with_parens}' not found or incorrectly placed after table '{table_sql_part}' in SQL: {sql}"  # noqa: E501
        else:  # columns_param is None
            # Find the 'INSERT INTO <table_name> DEFAULT VALUES' or 'INSERT INTO <table_name> VALUES' pattern
            match_pattern_default_values = (
                rf"INSERT INTO\s+{table_name_pattern_escaped}\s+DEFAULT VALUES"
            )
            match_pattern_values = rf"INSERT INTO\s+{table_name_pattern_escaped}\s+VALUES"

            assert (
                re.search(match_pattern_default_values, sql) is not None
                or re.search(match_pattern_values, sql) is not None
            ), f"Expected 'DEFAULT VALUES' or 'VALUES' after table '{table_sql_part}' in SQL: {sql}"

        # Check for returning clause
        if returning_param:
            assert "RETURNING" in sql
        else:
            assert "RETURNING" not in sql

        # Check for on_conflict clause
        if on_conflict_param:
            assert "ON CONFLICT" in sql
            if on_conflict_param.do_nothing:
                assert "DO NOTHING" in sql
            elif on_conflict_param.update_assignments:
                assert "DO UPDATE SET" in sql
        else:
            assert "ON CONFLICT" not in sql

        # Exact match for SQL and parameters (this can be complex due to dialect formatting)
        # For simplicity, we directly assert the expected SQL string and parameters
        assert sql == expected_sql
        assert params == expected_params

    # The following tests are replaced by the parameterized test above
    # def test_insert_with_values_source(self, dummy_dialect: DummyDialect): ...
    # def test_multi_row_insert_with_values_source(self, dummy_dialect: DummyDialect): ...

    def test_insert_with_select_source(self, dummy_dialect: DummyDialect):
        """Tests INSERT ... SELECT ... using SelectSource."""
        where_clause = WhereClause(
            dummy_dialect,
            condition=ComparisonPredicate(
                dummy_dialect,
                "=",
                Column(dummy_dialect, "status"),
                Parameter(dummy_dialect, "active"),
            ),
        )
        select_query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "name"), Column(dummy_dialect, "email")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "old_users")),
            where=where_clause,
        )
        source = SelectSource(dummy_dialect, select_query=select_query)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "new_users"),
            columns=["name", "email"],
            source=source,
        )
        sql, params = insert_expr.to_sql()
        expected_select = 'SELECT "name", "email" FROM "old_users" WHERE "status" = ?'
        assert sql == f'INSERT INTO "new_users" ("name", "email") {expected_select}'
        assert params == ("active",)

    def test_insert_with_default_values_source(self, dummy_dialect: DummyDialect):
        """Tests INSERT ... DEFAULT VALUES using DefaultValuesSource."""
        source = DefaultValuesSource(dummy_dialect)
        insert_expr = InsertStatement(
            dummy_dialect, into=Table(dummy_dialect, "settings"), source=source
        )
        sql, params = insert_expr.to_sql()
        assert sql == 'INSERT INTO "settings"  DEFAULT VALUES'
        assert params == ()

    def test_insert_with_returning_clause(self, dummy_dialect: DummyDialect):
        """Tests an INSERT statement with a RETURNING clause."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]])
        returning_clause = ReturningClause(
            dummy_dialect,
            expressions=[
                Column(dummy_dialect, "id"),
                Column(dummy_dialect, "created_at", name_need_quote=False),
            ],
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            columns=["name"],
            source=source,
            returning=returning_clause,
        )
        sql, params = insert_expr.to_sql()
        assert sql == 'INSERT INTO "users" ("name") VALUES (?) RETURNING "id", created_at'
        assert params == ("test",)

    def test_insert_on_conflict_do_nothing(self, dummy_dialect: DummyDialect):
        """Tests ON CONFLICT DO NOTHING for upsert."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[[Parameter(dummy_dialect, 1), Parameter(dummy_dialect, "test")]],
        )
        on_conflict = OnConflictClause(dummy_dialect, conflict_target=["id"], do_nothing=True)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            columns=["id", "name"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        assert (
            sql
            == 'INSERT INTO "products" ("id", "name") VALUES (?, ?) ON CONFLICT ("id") DO NOTHING'
        )
        assert params == (1, "test")

    def test_insert_on_conflict_do_update(self, dummy_dialect: DummyDialect):
        """Tests ON CONFLICT DO UPDATE for upsert."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[[Parameter(dummy_dialect, 1), Parameter(dummy_dialect, "Updated Name")]],
        )
        on_conflict = OnConflictClause(
            dummy_dialect,
            conflict_target=[Column(dummy_dialect, "id")],
            update_assignments={
                "name": Column(dummy_dialect, "name", "excluded"),
                "updated_at": current_timestamp(dummy_dialect),
            },
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            columns=["id", "name"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "products" ("id", "name") VALUES (?, ?) '
            'ON CONFLICT ("id") DO UPDATE SET "name" = "excluded"."name", '
            '"updated_at" = CURRENT_TIMESTAMP'
        )
        assert sql == expected_sql
        assert params == (1, "Updated Name")

    def test_insert_on_conflict_do_update_with_where(self, dummy_dialect: DummyDialect):
        """Tests ON CONFLICT DO UPDATE with a WHERE condition."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[[Parameter(dummy_dialect, 1), Parameter(dummy_dialect, "Updated Name")]],
        )
        on_conflict = OnConflictClause(
            dummy_dialect,
            conflict_target=["id"],
            update_assignments={"name": Column(dummy_dialect, "name", "excluded")},
            update_where=ComparisonPredicate(
                dummy_dialect,
                "=",
                Column(dummy_dialect, "is_active", "products"),
                Parameter(dummy_dialect, True),
            ),
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            columns=["id", "name"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "products" ("id", "name") VALUES (?, ?) '
            'ON CONFLICT ("id") DO UPDATE SET "name" = "excluded"."name" '
            'WHERE "products"."is_active" = ?'
        )
        assert sql == expected_sql
        assert params == (1, "Updated Name", True)

    def test_insert_validation_error_default_values_with_cols(self, dummy_dialect: DummyDialect):
        """Tests validation for using DefaultValuesSource with columns."""
        with pytest.raises(
            ValueError, match="'DEFAULT VALUES' source cannot be used with 'columns'."
        ):
            InsertStatement(
                dummy_dialect,
                into=Table(dummy_dialect, "settings"),
                source=DefaultValuesSource(dummy_dialect),
                columns=["id"],
            )

    def test_insert_validation_error_on_conflict_with_invalid_source(
        self, dummy_dialect: DummyDialect
    ):
        """Tests that 'on_conflict' raises an error with an unsupported source like DefaultValuesSource."""
        with pytest.raises(
            ValueError, match="'on_conflict' is only supported for 'VALUES' or 'SELECT' sources."
        ):
            InsertStatement(
                dummy_dialect,
                into=Table(dummy_dialect, "settings"),
                source=DefaultValuesSource(dummy_dialect),
                on_conflict=OnConflictClause(
                    dummy_dialect, conflict_target=["id"], do_nothing=True
                ),
            )

    def test_insert_with_table_expression(self, dummy_dialect: DummyDialect):
        """Tests that 'into' can be a NamedRelationRef."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]])
        insert_expr = InsertStatement(
            dummy_dialect, into=Table(dummy_dialect, "users"), columns=["name"], source=source
        )
        sql, params = insert_expr.to_sql()
        assert sql == 'INSERT INTO "users" ("name") VALUES (?)'
        assert params == ("test",)

    # region Extreme Value Tests

    @pytest.mark.parametrize(
        "columns_param, values_data, expected_sql, expected_params",
        [
            pytest.param(
                ["col1"],
                [[""]],
                'INSERT INTO "test_table" ("col1") VALUES (?)',
                ("",),
                id="single_empty_string",
            ),
            pytest.param(
                ["col1", "col2"],
                [["", ""]],
                'INSERT INTO "test_table" ("col1", "col2") VALUES (?, ?)',
                ("", ""),
                id="multiple_empty_strings",
            ),
        ],
    )
    def test_insert_empty_string_values(
        self, dummy_dialect: DummyDialect, columns_param, values_data, expected_sql, expected_params
    ):
        """Tests inserting empty string values."""
        values_list_expr = [[Parameter(dummy_dialect, val) for val in row] for row in values_data]
        source = ValuesSource(dummy_dialect, values_list=values_list_expr)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "test_table"),
            columns=columns_param,
            source=source,
        )
        sql, params = insert_expr.to_sql()
        assert sql == expected_sql
        assert params == expected_params

    @pytest.mark.parametrize(
        "columns_param, values_data, expected_sql, expected_params",
        [
            pytest.param(
                ["col1"],
                [[None]],
                'INSERT INTO "test_table" ("col1") VALUES (?)',
                (None,),
                id="single_null_value",
            ),
            pytest.param(
                ["col1", "col2"],
                [[None, "test"]],
                'INSERT INTO "test_table" ("col1", "col2") VALUES (?, ?)',
                (None, "test"),
                id="mixed_null_and_string",
            ),
            pytest.param(
                ["col1", "col2"],
                [[None, None]],
                'INSERT INTO "test_table" ("col1", "col2") VALUES (?, ?)',
                (None, None),
                id="multiple_null_values",
            ),
        ],
    )
    def test_insert_null_values(
        self, dummy_dialect: DummyDialect, columns_param, values_data, expected_sql, expected_params
    ):
        """Tests inserting explicit NULL values."""
        values_list_expr = [[Parameter(dummy_dialect, val) for val in row] for row in values_data]
        source = ValuesSource(dummy_dialect, values_list=values_list_expr)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "test_table"),
            columns=columns_param,
            source=source,
        )
        sql, params = insert_expr.to_sql()
        assert sql == expected_sql
        assert params == expected_params

    @pytest.mark.parametrize(
        "num_columns",
        [
            pytest.param(50, id="50_columns"),
            pytest.param(100, id="100_columns"),
        ],
    )
    def test_insert_large_number_of_columns(self, dummy_dialect: DummyDialect, num_columns: int):
        """Tests inserting into a large number of columns."""
        columns = [f"col{i}" for i in range(num_columns)]
        values = [f"value{i}" for i in range(num_columns)]

        values_list_expr = [[Parameter(dummy_dialect, val) for val in values]]
        source = ValuesSource(dummy_dialect, values_list=values_list_expr)
        insert_expr = InsertStatement(
            dummy_dialect, into=Table(dummy_dialect, "large_table"), columns=columns, source=source
        )

        expected_columns_sql = ", ".join([f'"{c}"' for c in columns])
        expected_placeholders = ", ".join(["?" for _ in range(num_columns)])
        expected_sql = (
            f'INSERT INTO "large_table" ({expected_columns_sql}) VALUES ({expected_placeholders})'
        )
        expected_params = tuple(values)

        sql, params = insert_expr.to_sql()
        assert sql == expected_sql
        assert params == expected_params

    @pytest.mark.parametrize(
        "string_length",
        [
            pytest.param(255, id="length_255"),
            pytest.param(1024, id="length_1024"),
            pytest.param(1024 * 10, id="length_10k"),
        ],
    )
    def test_insert_very_long_string_value(self, dummy_dialect: DummyDialect, string_length: int):
        """Tests inserting a very long string value."""
        long_string = "a" * string_length

        values_list_expr = [[Parameter(dummy_dialect, long_string)]]
        source = ValuesSource(dummy_dialect, values_list=values_list_expr)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "long_string_table"),
            columns=["text_col"],
            source=source,
        )

        expected_sql = 'INSERT INTO "long_string_table" ("text_col") VALUES (?)'
        expected_params = (long_string,)

        sql, params = insert_expr.to_sql()
        assert sql == expected_sql
        assert params == expected_params

    # endregion Extreme Value Tests

    # region Advanced ON CONFLICT Tests

    def test_on_conflict_multiple_columns_target(self, dummy_dialect: DummyDialect):
        """Tests ON CONFLICT with multiple columns as conflict target: ON CONFLICT (col1, col2)."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[
                [
                    Parameter(dummy_dialect, 1),
                    Parameter(dummy_dialect, "user@example.com"),
                    Parameter(dummy_dialect, "John"),
                ]
            ],
        )
        on_conflict = OnConflictClause(
            dummy_dialect, conflict_target=["col1", "col2"], do_nothing=True
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            columns=["id", "email", "name"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "users" ("id", "email", "name") VALUES (?, ?, ?) ON CONFLICT ("col1", "col2") DO NOTHING'
        )
        assert sql == expected_sql
        assert params == (1, "user@example.com", "John")

    def test_on_conflict_with_expression_target(self, dummy_dialect: DummyDialect):
        """Tests ON CONFLICT with an expression as conflict target: ON CONFLICT (LOWER(email))."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[
                [Parameter(dummy_dialect, 1), Parameter(dummy_dialect, "TEST@EXAMPLE.COM")]
            ],
        )
        on_conflict = OnConflictClause(
            dummy_dialect,
            conflict_target=[lower(dummy_dialect, Column(dummy_dialect, "email"))],
            do_nothing=True,
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            columns=["id", "email"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        # The dialect should format the expression target with parentheses if needed
        expected_sql = (
            'INSERT INTO "users" ("id", "email") VALUES (?, ?) '
            'ON CONFLICT (LOWER("email")) DO NOTHING'
        )
        assert sql == expected_sql
        assert params == (1, "TEST@EXAMPLE.COM")

    def test_on_conflict_update_multiple_columns_complex(self, dummy_dialect: DummyDialect):
        """Tests DO UPDATE SET with mixed excluded and table references for multiple columns."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[
                [
                    Parameter(dummy_dialect, 1),
                    Parameter(dummy_dialect, "new_name"),
                    Parameter(dummy_dialect, 5),
                ]
            ],
        )
        on_conflict = OnConflictClause(
            dummy_dialect,
            conflict_target=["id"],
            update_assignments={
                "name": Column(dummy_dialect, "name", "excluded"),  # col1 = excluded.col1
                "score": ArithmeticOperation(
                    dummy_dialect,
                    "add",
                    Column(dummy_dialect, "score", table="users"),
                    Column(dummy_dialect, "new_score", table="excluded"),
                ),
            },
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            columns=["id", "name", "new_score"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        # Expecting score = users.score + excluded.new_score
        expected_sql = (
            'INSERT INTO "users" ("id", "name", "new_score") VALUES (?, ?, ?) '
            'ON CONFLICT ("id") DO UPDATE SET "name" = "excluded"."name", "score" = "users"."score" + "excluded"."new_score"'  # noqa: E501
        )
        assert sql == expected_sql
        assert params == (1, "new_name", 5)

    def test_on_conflict_update_where_with_complex_predicate(self, dummy_dialect: DummyDialect):
        """Tests DO UPDATE WHERE clause with a complex predicate."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[
                [
                    Parameter(dummy_dialect, 1),
                    Parameter(dummy_dialect, "inactive"),
                    Parameter(dummy_dialect, 10),
                ]
            ],
        )
        on_conflict = OnConflictClause(
            dummy_dialect,
            conflict_target=["id"],
            do_nothing=False,  # Must be False to allow update_assignments
            update_assignments={
                "status": Column(dummy_dialect, "status", "excluded"),
                "priority": Column(dummy_dialect, "priority", "excluded"),
            },
            update_where=(
                ComparisonPredicate(
                    dummy_dialect,
                    "=",
                    Column(dummy_dialect, "status", "users"),
                    Parameter(dummy_dialect, "active"),
                )
            )
            & (
                ComparisonPredicate(
                    dummy_dialect,
                    ">",
                    Column(dummy_dialect, "priority", "excluded"),
                    Column(dummy_dialect, "priority", "users"),
                )
            ),
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            columns=["id", "status", "priority"],
            source=source,
            on_conflict=on_conflict,
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "users" ("id", "status", "priority") VALUES (?, ?, ?) '
            'ON CONFLICT ("id") DO UPDATE SET "status" = "excluded"."status", "priority" = "excluded"."priority" '
            'WHERE "users"."status" = ? AND "excluded"."priority" > "users"."priority"'
        )
        assert sql == expected_sql
        assert params == (1, "inactive", 10, "active")

    # endregion Advanced ON CONFLICT Tests

    # region Multiple ON CONFLICT Clauses Tests

    def test_insert_multiple_on_conflict_clauses(self, dummy_dialect: DummyDialect):
        """Tests that a list of OnConflictClause objects renders multiple ON CONFLICT clauses."""
        source = ValuesSource(
            dummy_dialect,
            values_list=[[Parameter(dummy_dialect, 1), Parameter(dummy_dialect, "test")]],
        )
        clause1 = OnConflictClause(dummy_dialect, conflict_target=["id"], do_nothing=True)
        clause2 = OnConflictClause(
            dummy_dialect,
            conflict_target=["name"],
            update_assignments={"name": Column(dummy_dialect, "name", "excluded")},
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            columns=["id", "name"],
            source=source,
            on_conflict=[clause1, clause2],
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "products" ("id", "name") VALUES (?, ?) '
            'ON CONFLICT ("id") DO NOTHING '
            'ON CONFLICT ("name") DO UPDATE SET "name" = "excluded"."name"'
        )
        assert sql == expected_sql
        assert params == (1, "test")

    def test_insert_multiple_on_conflict_clauses_all_do_nothing(self, dummy_dialect: DummyDialect):
        """Tests multiple ON CONFLICT clauses all using DO NOTHING."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, 1)]])
        clauses = [
            OnConflictClause(dummy_dialect, conflict_target=["col_a"], do_nothing=True),
            OnConflictClause(dummy_dialect, conflict_target=["col_b"], do_nothing=True),
            OnConflictClause(dummy_dialect, conflict_target=["col_c"], do_nothing=True),
        ]
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "t"),
            columns=["val"],
            source=source,
            on_conflict=clauses,
        )
        sql, params = insert_expr.to_sql()
        assert sql.count("ON CONFLICT") == 3
        assert sql == (
            'INSERT INTO "t" ("val") VALUES (?) '
            'ON CONFLICT ("col_a") DO NOTHING '
            'ON CONFLICT ("col_b") DO NOTHING '
            'ON CONFLICT ("col_c") DO NOTHING'
        )
        assert params == (1,)

    def test_insert_multiple_on_conflict_with_where(self, dummy_dialect: DummyDialect):
        """Tests multiple ON CONFLICT clauses where one carries a WHERE predicate."""
        source = ValuesSource(
            dummy_dialect, values_list=[[Parameter(dummy_dialect, 1), Parameter(dummy_dialect, 10)]]
        )
        clause1 = OnConflictClause(dummy_dialect, conflict_target=["id"], do_nothing=True)
        clause2 = OnConflictClause(
            dummy_dialect,
            conflict_target=["name"],
            update_assignments={"qty": Column(dummy_dialect, "qty", "excluded")},
            update_where=ComparisonPredicate(
                dummy_dialect,
                ">",
                Column(dummy_dialect, "qty", "products"),
                Column(dummy_dialect, "qty", "excluded"),
            ),
        )
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            columns=["id", "qty"],
            source=source,
            on_conflict=[clause1, clause2],
        )
        sql, params = insert_expr.to_sql()
        expected_sql = (
            'INSERT INTO "products" ("id", "qty") VALUES (?, ?) '
            'ON CONFLICT ("id") DO NOTHING '
            'ON CONFLICT ("name") DO UPDATE SET "qty" = "excluded"."qty" '
            'WHERE "products"."qty" > "excluded"."qty"'
        )
        assert sql == expected_sql
        assert params == (1, 10)

    def test_insert_single_on_conflict_scalar_remains_unchanged(self, dummy_dialect: DummyDialect):
        """Tests that passing a single OnConflictClause still produces identical SQL (backward compat)."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, 1)]])
        clause = OnConflictClause(dummy_dialect, conflict_target=["id"], do_nothing=True)
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "t"),
            columns=["val"],
            source=source,
            on_conflict=clause,
        )
        sql, params = insert_expr.to_sql()
        assert sql == 'INSERT INTO "t" ("val") VALUES (?) ON CONFLICT ("id") DO NOTHING'
        assert params == (1,)
        assert isinstance(insert_expr.on_conflict, list)

    # endregion Multiple ON CONFLICT Clauses Tests

    # --- Validation failure tests ---
    # Note: ``into`` is checked by the dialect formatter that renders the INTO
    # target, so it is asserted at render time; the remaining parameters below
    # are checked by the expression's own validate().

    def test_insert_expression_invalid_into_type_after_construction(
        self, dummy_dialect: DummyDialect
    ):
        """Tests that the INSERT formatter raises TypeError for a non-Table ``into``.

        Construction succeeds: the statement keeps what it was given, and the
        dialect that would render it as an INTO target is the one that refuses.
        """
        insert_expr = InsertStatement(
            dummy_dialect,
            into=123,
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        with pytest.raises(TypeError, match=r"into must be a Table, got int"):
            insert_expr.to_sql()

    def test_insert_expression_invalid_source_type(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement raises TypeError for invalid source parameter type."""
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        # Manually assign invalid type to trigger validation error
        insert_expr.source = 456  # Invalid type - should be InsertDataSource

        with pytest.raises(TypeError, match=r"source must be InsertDataSource, got <class 'int'>"):
            insert_expr.validate(strict=True)

    def test_insert_expression_invalid_columns_type(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement raises TypeError for invalid columns parameter type."""
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        # Manually assign invalid type to trigger validation error
        insert_expr.columns = "invalid"  # Invalid type - should be list or None

        with pytest.raises(
            TypeError, match=r"columns must be list of strings or None, got <class 'str'>"
        ):
            insert_expr.validate(strict=True)

    def test_insert_expression_invalid_on_conflict_type(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement raises TypeError for invalid on_conflict parameter type."""
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        # Manually assign invalid type to trigger validation error
        insert_expr.on_conflict = 789  # Invalid type - should be OnConflictClause

        with pytest.raises(
            TypeError, match=r"on_conflict must be OnConflictClause or list, got <class 'int'>"
        ):
            insert_expr.validate(strict=True)

    def test_insert_expression_invalid_on_conflict_constructor_type(
        self, dummy_dialect: DummyDialect
    ):
        """Tests that InsertStatement raises TypeError when on_conflict is not a clause or list of clauses."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]])
        with pytest.raises(
            TypeError, match=r"on_conflict must be OnConflictClause or list of OnConflictClause"
        ):
            InsertStatement(
                dummy_dialect, into=Table(dummy_dialect, "users"), source=source, on_conflict=123
            )

    def test_insert_expression_invalid_on_conflict_list_item(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement raises TypeError when a list item is not an OnConflictClause."""
        source = ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]])
        with pytest.raises(
            TypeError, match=r"on_conflict\[1\] must be OnConflictClause, got <class 'int'>"
        ):
            InsertStatement(
                dummy_dialect,
                into=Table(dummy_dialect, "users"),
                source=source,
                on_conflict=[
                    OnConflictClause(dummy_dialect, conflict_target=["id"], do_nothing=True),
                    123,
                ],
            )

    def test_insert_expression_invalid_returning_type(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement raises TypeError for invalid returning parameter type."""
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        # Manually assign invalid type to trigger validation error
        insert_expr.returning = 999  # Invalid type - should be ReturningClause

        with pytest.raises(
            TypeError, match=r"returning must be ReturningClause, got <class 'int'>"
        ):
            insert_expr.validate(strict=True)

    def test_insert_expression_validate_with_strict_false(self, dummy_dialect: DummyDialect):
        """Tests that InsertStatement.validate with strict=False skips validation."""
        insert_expr = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "users"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "test")]]),
        )
        # Manually assign invalid type that would normally cause an error
        insert_expr.source = 999  # Invalid type - should be InsertDataSource

        # With strict=False, validation should pass without raising an error
        insert_expr.validate(strict=False)  # Should not raise any exception

        # Also test with valid parameters and strict=False
        insert_expr_valid = InsertStatement(
            dummy_dialect,
            into=Table(dummy_dialect, "products"),
            source=ValuesSource(dummy_dialect, values_list=[[Parameter(dummy_dialect, "widget")]]),
        )
        insert_expr_valid.validate(strict=False)  # Should not raise any exception
        assert True  # Just to ensure the test passes
