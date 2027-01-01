# tests/rhosocial/activerecord_test/feature/backend/dummy/ddl/test_statements_create_drop_index.py
import pytest
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import Column, ComparisonPredicate, Parameter
from rhosocial.activerecord.backend.expression.statements import CreateIndexStatement, DropIndexStatement
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.expression.objects import Index
from rhosocial.activerecord.backend.expression.objects import Table


class SchemaQualifiedDialect(DummyDialect):
    """Dummy dialect that accepts schema qualification, but not on CREATE INDEX."""

    def supports_schema_qualification(self) -> bool:
        return True


class SchemaQualifyingCreateIndexDialect(SchemaQualifiedDialect):
    """Dialect that genuinely accepts a schema-qualified index in CREATE INDEX."""

    def supports_create_index_schema_qualification(self) -> bool:
        return True


class TestCreateDropIndexStatements:
    """Tests for CREATE INDEX and DROP INDEX statements."""

    def test_basic_create_index(self, dummy_dialect: DummyDialect):
        """Tests basic CREATE INDEX statement."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_email"), table=Table(dummy_dialect, "users"), columns=["email"]
        )
        sql, params = create_index.to_sql()

        assert 'CREATE INDEX "idx_users_email"' in sql
        assert 'ON "users"' in sql
        assert '"email"' in sql
        assert params == ()

    def test_create_unique_index(self, dummy_dialect: DummyDialect):
        """Tests CREATE UNIQUE INDEX statement."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_username"), table=Table(dummy_dialect, "users"), columns=["username"], unique=True
        )
        sql, params = create_index.to_sql()

        assert "CREATE UNIQUE INDEX" in sql
        assert '"idx_users_username"' in sql
        assert 'ON "users"' in sql
        assert params == ()

    def test_create_index_if_not_exists(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX IF NOT EXISTS statement."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_email"), table=Table(dummy_dialect, "users"), columns=["email"], if_not_exists=True
        )
        sql, params = create_index.to_sql()

        assert "CREATE INDEX IF NOT EXISTS" in sql
        assert params == ()

    def test_create_composite_index(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with multiple columns."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_orders_user_date"), table=Table(dummy_dialect, "orders"), columns=["user_id", "created_at"]
        )
        sql, params = create_index.to_sql()

        assert 'CREATE INDEX "idx_orders_user_date"' in sql
        assert 'ON "orders"' in sql
        assert '"user_id"' in sql
        assert '"created_at"' in sql
        assert params == ()

    def test_create_index_with_type(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with index type."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_name_hash"), table=Table(dummy_dialect, "users"), columns=["name"], index_type="HASH"
        )
        sql, params = create_index.to_sql()

        assert "USING HASH" in sql
        assert params == ()

    def test_create_index_with_where_clause(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with WHERE clause (partial index)."""
        where_condition = ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "status"),
            Parameter(dummy_dialect, "active", inline=True)
        )
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_active_users"), table=Table(dummy_dialect, "users"), columns=["email"], where=where_condition
        )
        sql, params = create_index.to_sql()

        assert 'CREATE INDEX "idx_active_users"' in sql
        # DDL clauses accept no bind parameters: WHERE literals are inline
        # (the CreateIndexStatement inlines its WHERE at construction).
        assert 'WHERE "status" = \'active\'' in sql
        assert params == ()

    def test_create_index_with_include(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with INCLUDE clause."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_email"), table=Table(dummy_dialect, "users"), columns=["email"], include=["id", "name"]
        )
        sql, params = create_index.to_sql()

        assert 'INCLUDE ("id", "name")' in sql
        assert params == ()

    def test_create_index_with_tablespace(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with TABLESPACE."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_large_table"), table=Table(dummy_dialect, "large_table"), columns=["id"], tablespace="fast_ssd"
        )
        sql, params = create_index.to_sql()

        assert 'TABLESPACE "fast_ssd"' in sql
        assert params == ()

    def test_create_index_with_expression_column(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with expression as column."""
        from rhosocial.activerecord.backend.expression import FunctionCall

        lower_expr = FunctionCall(dummy_dialect, "LOWER", Column(dummy_dialect, "email"))
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_users_email_lower"), table=Table(dummy_dialect, "users"), columns=[lower_expr]
        )
        sql, params = create_index.to_sql()

        assert 'LOWER("email")' in sql
        assert params == ()

    def test_basic_drop_index(self, dummy_dialect: DummyDialect):
        """Tests basic DROP INDEX statement."""
        drop_index = DropIndexStatement(dummy_dialect, index=Index(dummy_dialect, "idx_users_email"))
        sql, params = drop_index.to_sql()

        assert sql == 'DROP INDEX "idx_users_email"'
        assert params == ()

    def test_drop_index_if_exists(self, dummy_dialect: DummyDialect):
        """Tests DROP INDEX IF EXISTS statement."""
        drop_index = DropIndexStatement(dummy_dialect, index=Index(dummy_dialect, "idx_old_index"), if_exists=True)
        sql, params = drop_index.to_sql()

        assert sql == 'DROP INDEX IF EXISTS "idx_old_index"'
        assert params == ()

    def test_drop_index_with_table_name(self, dummy_dialect: DummyDialect):
        """Tests DROP INDEX with table context."""
        drop_index = DropIndexStatement(dummy_dialect, index=Index(dummy_dialect, "idx_orders_status"), table=Table(dummy_dialect, "orders"))
        sql, params = drop_index.to_sql()

        assert sql == 'DROP INDEX "idx_orders_status" ON "orders"'
        assert params == ()

    def test_drop_index_if_exists_with_table_name(self, dummy_dialect: DummyDialect):
        """Tests DROP INDEX IF EXISTS with table context."""
        drop_index = DropIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_old_index"), table=Table(dummy_dialect, "old_table"), if_exists=True
        )
        sql, params = drop_index.to_sql()

        assert sql == 'DROP INDEX IF EXISTS "idx_old_index" ON "old_table"'
        assert params == ()

    def test_index_roundtrip_creation_and_deletion(self, dummy_dialect: DummyDialect):
        """Tests creating an index and then dropping it."""
        create_index = CreateIndexStatement(
            dummy_dialect, index=Index(dummy_dialect, "idx_test"), table=Table(dummy_dialect, "test_table"), columns=["id"]
        )
        create_sql, create_params = create_index.to_sql()

        drop_index = DropIndexStatement(dummy_dialect, index=Index(dummy_dialect, "idx_test"))
        drop_sql, drop_params = drop_index.to_sql()

        assert 'CREATE INDEX "idx_test"' in create_sql
        assert 'DROP INDEX "idx_test"' == drop_sql
        assert create_params == ()
        assert drop_params == ()

    @pytest.mark.parametrize(
        "index_name,expected_identifier",
        [
            pytest.param("simple_index", '"simple_index"', id="simple_name"),
            pytest.param("index_with_underscores", '"index_with_underscores"', id="underscore_name"),
            pytest.param("IndexWithCamelCase", '"IndexWithCamelCase"', id="camelcase_name"),
            pytest.param("index-with-hyphens", '"index-with-hyphens"', id="hyphen_name"),
        ],
    )
    def test_create_index_various_names(self, dummy_dialect: DummyDialect, index_name, expected_identifier):
        """Tests CREATE INDEX with various index name formats."""
        create_index = CreateIndexStatement(
            dummy_dialect,
            index=Index(dummy_dialect, index_name),
            table=Table(dummy_dialect, "users"),
            columns=["id"],
        )
        sql, params = create_index.to_sql()

        assert f"CREATE INDEX {expected_identifier}" in sql
        assert params == ()

    def test_create_index_all_options(self, dummy_dialect: DummyDialect):
        """Tests CREATE INDEX with all options."""
        where_condition = ComparisonPredicate(
            dummy_dialect,
            "=",
            Column(dummy_dialect, "active"),
            Parameter(dummy_dialect, True, inline=True)
        )
        create_index = CreateIndexStatement(
            dummy_dialect,
            index=Index(dummy_dialect, "idx_complex"),
            table=Table(dummy_dialect, "users"),
            columns=["email", "username"],
            unique=True,
            if_not_exists=True,
            index_type="BTREE",
            where=where_condition,
            include=["created_at"],
            tablespace="index_space",
        )
        sql, params = create_index.to_sql()

        assert "CREATE UNIQUE INDEX IF NOT EXISTS" in sql
        assert "USING BTREE" in sql
        assert '"email"' in sql
        assert '"username"' in sql
        assert "INCLUDE" in sql
        # DDL clauses accept no bind parameters: WHERE literals are inline.
        assert 'WHERE "active" = TRUE' in sql
        assert "TABLESPACE" in sql
        # DDL clauses accept no bind parameters: WHERE literals are inline.
        assert params == ()


class TestIndexDefinitionExpressionColumns:
    """Functional / expression index columns in an inline IndexDefinition."""

    def test_expression_column_renders(self, dummy_dialect: DummyDialect):
        from rhosocial.activerecord.backend.expression import FunctionCall
        from rhosocial.activerecord.backend.expression.statements import IndexDefinition

        idx = IndexDefinition(
            dummy_dialect,
            "idx_lower_name",
            [FunctionCall(dummy_dialect, "LOWER", Column(dummy_dialect, "name"))],
        )
        sql, params = idx.to_sql()
        assert 'LOWER("name")' in sql
        assert params == ()


class TestCreateIndexSchemaQualification:
    """CREATE INDEX position does not carry the index schema the table does."""

    def test_default_capability_is_false(self):
        dialect = SchemaQualifiedDialect()
        assert dialect.supports_create_index_schema_qualification() is False

    def test_same_schema_index_renders_bare_and_table_carries_schema(self):
        dialect = SchemaQualifiedDialect()
        create_index = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_email", schema_name="x"),
            table=Table(dialect, "users", schema_name="x"),
            columns=["email"],
        )

        sql, params = create_index.to_sql()

        assert sql == 'CREATE INDEX "idx_users_email" ON "x"."users" ("email")'
        assert params == ()

    def test_mismatched_schema_raises_with_a_suggestion(self):
        dialect = SchemaQualifiedDialect()
        create_index = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_email", schema_name="other"),
            table=Table(dialect, "users", schema_name="x"),
            columns=["email"],
        )

        with pytest.raises(UnsupportedFeatureError) as excinfo:
            create_index.to_sql()

        assert "schema-qualified index name in CREATE INDEX" in str(excinfo.value)
        assert excinfo.value.suggestion is not None
        assert "name the index bare; its schema is the table's" in excinfo.value.suggestion

    def test_dialect_that_accepts_qualified_create_index_renders_it(self):
        dialect = SchemaQualifyingCreateIndexDialect()
        create_index = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_email", schema_name="x"),
            table=Table(dialect, "users", schema_name="x"),
            columns=["email"],
        )

        sql, params = create_index.to_sql()

        assert sql == 'CREATE INDEX "x"."idx_users_email" ON "x"."users" ("email")'
        assert params == ()

    def test_drop_index_keeps_its_schema_qualification(self):
        dialect = SchemaQualifiedDialect()
        drop_index = DropIndexStatement(
            dialect, index=Index(dialect, "idx_users_email", schema_name="x")
        )

        sql, params = drop_index.to_sql()

        assert sql == 'DROP INDEX "x"."idx_users_email"'
        assert params == ()

    def test_schema_mismatch_raises_on_dialect_without_schema_namespace(
        self, dummy_dialect: DummyDialect
    ):
        create_index = CreateIndexStatement(
            dummy_dialect,
            index=Index(dummy_dialect, "idx_users_email", schema_name="x"),
            table=Table(dummy_dialect, "users", schema_name="x"),
            columns=["email"],
        )

        with pytest.raises(UnsupportedFeatureError):
            create_index.to_sql()
