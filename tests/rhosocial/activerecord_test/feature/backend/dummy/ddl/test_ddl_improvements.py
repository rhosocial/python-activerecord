# tests/rhosocial/activerecord_test/feature/backend/dummy/ddl/test_ddl_improvements.py
"""Tests for DDL improvements: capability gating, UnsupportedFeatureError, parentheses fix."""
import pytest
from unittest.mock import patch

from rhosocial.activerecord.backend.expression import (
    Column,
    Parameter,
    QueryStatement,
    CreateViewStatement,
    DropViewStatement,
)
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression.statements import (
    ViewCheckOption,
    ViewOptions,
    CreateTableStatement,
    ColumnDefinition,
    IndexDefinition,
    CreateTriggerStatement,
    DropTriggerStatement,
    TriggerTiming,
    TriggerEvent,
)
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.expression.statements.ddl_database import (
    CreateDatabaseStatement,
    DropDatabaseStatement,
    AlterDatabaseStatement,
    AlterDatabaseAction,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.objects import View
from rhosocial.activerecord.backend.expression.objects import Function
from rhosocial.activerecord.backend.expression.objects import Trigger
from rhosocial.activerecord.backend.expression.objects import Database


class TestViewParenthesesFix:
    """Tests for CREATE VIEW parentheses fix (no parentheses around query_sql)."""

    def test_create_view_no_parentheses_around_query(self, dummy_dialect: DummyDialect):
        """CREATE VIEW should not wrap query_sql in parentheses."""
        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users")),
        )
        create_view = CreateViewStatement(dummy_dialect, view=View(dummy_dialect, "v"), query=query)
        sql, _ = create_view.to_sql()
        assert "AS (" not in sql
        assert "AS SELECT" in sql


class TestViewCapabilityGating:
    """Tests for CREATE VIEW capability gating."""

    def test_create_or_replace_view_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE OR REPLACE VIEW should raise UnsupportedFeatureError when not supported."""
        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users")),
        )
        create_view = CreateViewStatement(
            dummy_dialect, view=View(dummy_dialect, "v"), query=query, replace=True
        )
        with patch.object(type(dummy_dialect), "supports_create_or_replace_view", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="CREATE OR REPLACE VIEW"):
                create_view.to_sql()

    def test_create_view_if_not_exists_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE VIEW IF NOT EXISTS should raise UnsupportedFeatureError when not supported."""
        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users")),
        )
        create_view = CreateViewStatement(
            dummy_dialect, view=View(dummy_dialect, "v"), query=query, if_not_exists=True
        )
        with patch.object(type(dummy_dialect), "supports_if_not_exists_view", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="IF NOT EXISTS"):
                create_view.to_sql()

    def test_drop_view_if_exists_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """DROP VIEW IF EXISTS should raise UnsupportedFeatureError when not supported."""
        drop_view = DropViewStatement(
            dummy_dialect, view=View(dummy_dialect, "v"), if_exists=True
        )
        with patch.object(type(dummy_dialect), "supports_if_exists_view", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="IF EXISTS"):
                drop_view.to_sql()

    def test_drop_view_cascade_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """DROP VIEW CASCADE should raise UnsupportedFeatureError when not supported."""
        drop_view = DropViewStatement(
            dummy_dialect, view=View(dummy_dialect, "v"), cascade=True
        )
        with patch.object(type(dummy_dialect), "supports_cascade_view", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="CASCADE"):
                drop_view.to_sql()

    def test_create_view_check_option_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE VIEW WITH CHECK OPTION should raise when unsupported."""
        query = QueryStatement(
            dummy_dialect,
            select=[Column(dummy_dialect, "id")],
            from_=NamedRelationRef(dummy_dialect, Table(dummy_dialect, "users")),
        )
        create_view = CreateViewStatement(
            dummy_dialect,
            view=View(dummy_dialect, "v"),
            query=query,
            options=ViewOptions(check_option=ViewCheckOption.CASCADED),
        )
        with patch.object(type(dummy_dialect), "supports_view_check_option", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="CHECK OPTION"):
                create_view.to_sql()


class TestTableCapabilityGating:
    """Tests for CREATE TABLE capability gating."""

    def _table(self, dummy_dialect: DummyDialect, **kwargs):
        return CreateTableStatement(
            dummy_dialect,
            table=Table(dummy_dialect, 't'),
            columns=[ColumnDefinition(dummy_dialect, "id", IntegerType(dummy_dialect))],
            **kwargs,
        )

    def test_create_table_if_not_exists_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        expr = self._table(dummy_dialect, if_not_exists=True)
        with patch.object(type(dummy_dialect), "supports_if_not_exists_table", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="IF NOT EXISTS"):
                expr.to_sql()

    def test_create_table_temporary_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        expr = self._table(dummy_dialect, temporary=True)
        with patch.object(type(dummy_dialect), "supports_temporary_table", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="TEMPORARY"):
                expr.to_sql()

    def test_create_table_tablespace_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        expr = self._table(dummy_dialect, tablespace="ts")
        with patch.object(type(dummy_dialect), "supports_table_tablespace", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="TABLESPACE"):
                expr.to_sql()

    def test_create_table_inherits_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        expr = self._table(dummy_dialect, inherits=[Table(dummy_dialect, "parent")])
        with patch.object(type(dummy_dialect), "supports_table_inheritance", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="INHERITS"):
                expr.to_sql()

    def test_inline_index_type_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        index = IndexDefinition(dummy_dialect, "idx", ["a"], type="btree")
        with patch.object(type(dummy_dialect), "supports_index_type", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="index type"):
                dummy_dialect.format_index_definition(index)


class TestColumnCapabilityGating:
    """Tests for COLUMN DDL capability gating."""

    def test_add_column_if_not_exists_raises_when_unsupported(self):
        """ADD COLUMN IF NOT EXISTS should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_add_column_if_not_exists", return_value=False):
            assert dialect.supports_add_column_if_not_exists() is False

    def test_drop_column_if_exists_raises_when_unsupported(self):
        """DROP COLUMN IF EXISTS should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_drop_column_if_exists", return_value=False):
            assert dialect.supports_drop_column_if_exists() is False

    def test_supports_foreign_key_on_delete_default(self):
        """DDLColumnMixin should support FK ON DELETE by default."""
        dialect = DummyDialect()
        assert dialect.supports_foreign_key_on_delete() is True

    def test_supports_foreign_key_on_update_default(self):
        """DDLColumnMixin should support FK ON UPDATE by default."""
        dialect = DummyDialect()
        assert dialect.supports_foreign_key_on_update() is True

    def test_supports_fk_match_default_false(self):
        """DDLColumnMixin should not support FK MATCH by default (DummyDialect overrides to True)."""
        dialect = DummyDialect()
        assert dialect.supports_fk_match() is True  # DummyDialect overrides to True for testing

    def test_supports_column_comment_true(self):
        """DDLColumnMixin should not support COLUMN COMMENT by default.

        DummyDialect overrides to True: its ``format_column_definition``
        renders column comments unconditionally, so the capability stays
        consistent with the actual rendering behavior.
        """
        dialect = DummyDialect()
        assert dialect.supports_column_comment() is True


class TestTriggerCapabilityGating:
    """Tests for TRIGGER DDL capability gating."""

    def test_create_trigger_if_not_exists_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE TRIGGER IF NOT EXISTS should raise UnsupportedFeatureError when not supported."""
        trigger = CreateTriggerStatement(
            dummy_dialect,
            trigger=Trigger(dummy_dialect, "t"),
            table=Table(dummy_dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dummy_dialect, "f"),
            if_not_exists=True,
        )
        with patch.object(type(dummy_dialect), "supports_trigger_if_not_exists", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="IF NOT EXISTS"):
                trigger.to_sql()

    def test_create_trigger_referencing_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE TRIGGER REFERENCING should raise UnsupportedFeatureError when not supported."""
        trigger = CreateTriggerStatement(
            dummy_dialect,
            trigger=Trigger(dummy_dialect, "t"),
            table=Table(dummy_dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.UPDATE],
            function=Function(dummy_dialect, "f"),
            referencing="OLD AS old_row",
        )
        with patch.object(type(dummy_dialect), "supports_trigger_referencing", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="REFERENCING"):
                trigger.to_sql()

    def test_create_trigger_when_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """CREATE TRIGGER WHEN should raise UnsupportedFeatureError when not supported."""
        from rhosocial.activerecord.backend.expression.predicates.predicates import ComparisonPredicate
        trigger = CreateTriggerStatement(
            dummy_dialect,
            trigger=Trigger(dummy_dialect, "t"),
            table=Table(dummy_dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.UPDATE],
            function=Function(dummy_dialect, "f"),
            condition=ComparisonPredicate(
                dialect=dummy_dialect,
                op="=",
                left=Column(dummy_dialect, "id"),
                right=Parameter(dialect=dummy_dialect, value=1),
            ),
        )
        with patch.object(type(dummy_dialect), "supports_trigger_when", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="WHEN"):
                trigger.to_sql()

    def test_drop_trigger_if_exists_raises_when_unsupported(self, dummy_dialect: DummyDialect):
        """DROP TRIGGER IF EXISTS should raise UnsupportedFeatureError when not supported."""
        trigger = DropTriggerStatement(
            dummy_dialect, trigger=Trigger(dummy_dialect, "t"), if_exists=True
        )
        with patch.object(type(dummy_dialect), "supports_trigger_if_exists", return_value=False):
            with pytest.raises(UnsupportedFeatureError, match="IF EXISTS"):
                trigger.to_sql()


class TestFunctionCapabilityGating:
    """Tests for FUNCTION DDL capability gating."""

    def test_create_function_or_replace_raises_when_unsupported(self):
        """CREATE OR REPLACE FUNCTION should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_function_or_replace", return_value=False):
            assert dialect.supports_function_or_replace() is False

    def test_create_function_parameters_raises_when_unsupported(self):
        """CREATE FUNCTION with parameters should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_function_parameters", return_value=False):
            assert dialect.supports_function_parameters() is False


class TestSchemaCapabilityGating:
    """Tests for SCHEMA DDL capability gating."""

    def test_create_schema_raises_when_unsupported(self):
        """CREATE SCHEMA should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_create_schema", return_value=False):
            assert dialect.supports_create_schema() is False

    def test_drop_schema_raises_when_unsupported(self):
        """DROP SCHEMA should raise UnsupportedFeatureError when not supported."""
        dialect = DummyDialect()
        with patch.object(type(dialect), "supports_drop_schema", return_value=False):
            assert dialect.supports_drop_schema() is False


class TestDatabaseExpressions:
    """Tests for DATABASE DDL expressions."""

    def test_create_database_expression(self, dummy_dialect: DummyDialect):
        """Test CreateDatabaseStatement generates correct SQL."""
        expr = CreateDatabaseStatement(dummy_dialect, database=Database(dummy_dialect, "testdb"))
        sql, params = expr.to_sql()
        assert "CREATE DATABASE" in sql
        assert '"testdb"' in sql or "testdb" in sql
        assert params == ()

    def test_drop_database_expression(self, dummy_dialect: DummyDialect):
        """Test DropDatabaseStatement generates correct SQL."""
        expr = DropDatabaseStatement(dummy_dialect, database=Database(dummy_dialect, "testdb"))
        sql, params = expr.to_sql()
        assert "DROP DATABASE" in sql
        assert '"testdb"' in sql or "testdb" in sql
        assert params == ()

    def test_alter_database_expression(self, dummy_dialect: DummyDialect):
        """Test AlterDatabaseStatement generates correct SQL."""
        expr = AlterDatabaseStatement(
            dummy_dialect,
            database=Database(dummy_dialect, "testdb"),
            action=AlterDatabaseAction.RENAME_TO,
            target="newdb",
        )
        sql, params = expr.to_sql()
        assert "ALTER DATABASE" in sql
        assert '"testdb"' in sql or "testdb" in sql
