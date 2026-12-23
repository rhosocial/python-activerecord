# tests/rhosocial/activerecord_test/feature/basic/schema_resolution/test_schema_resolution.py
"""Effective schema resolution: model declaration first, connection default second.

The resolved schema qualifies SQL object references (DQL/DML/DDL). When neither
the model nor the connection names a schema, object names stay unqualified.
No session setting is involved.
"""

import asyncio
from typing import ClassVar, Optional

from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteInMemoryConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.base.derivation import _TableDeriver
from rhosocial.activerecord.base.field_proxy import FieldProxy
from rhosocial.activerecord.model import ActiveRecord, AsyncActiveRecord
from rhosocial.activerecord.relation import BelongsTo, HasMany


class SchemaCapableSQLiteDialect(SQLiteDialect):
    """SQLite dialect stub that accepts schema qualification for SQL inspection."""

    def supports_schema(self) -> bool:
        return True

    def supports_schema_qualification(self) -> bool:
        return True


class ConnectionDefaultBackend(SQLiteBackend):
    """SQLite backend exercising the connection-level default schema hook."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._dialect = SchemaCapableSQLiteDialect()

    def get_default_schema(self) -> Optional[str]:
        return "connection_schema"


class DeclaredSchemaModel(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "schema_items"

    @classmethod
    def schema_name(cls):
        return "model_schema"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""


class UndeclaredSchemaModel(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "schema_items"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""


class AsyncUndeclaredSchemaModel(AsyncActiveRecord):
    @classmethod
    def table_name(cls):
        return "schema_items"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""


class SchemaRelationAuthor(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "schema_relation_authors"

    @classmethod
    def schema_name(cls):
        return "model_schema"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""

    books: ClassVar[HasMany["SchemaRelationBook"]] = HasMany(
        foreign_key="author_id",
        inverse_of="author",
    )


class SchemaRelationBook(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "schema_relation_books"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    author_id: int = 0
    title: str = ""

    author: ClassVar[BelongsTo["SchemaRelationAuthor"]] = BelongsTo(
        foreign_key="author_id",
        inverse_of="books",
    )


class TestEffectiveSchemaName:
    def teardown_method(self):
        for model in (DeclaredSchemaModel, UndeclaredSchemaModel):
            model.__backend__ = None

    def test_model_declaration_wins_over_connection_default(self):
        DeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        assert DeclaredSchemaModel.effective_schema_name() == "model_schema"

    def test_undeclared_model_uses_connection_default(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        assert UndeclaredSchemaModel.effective_schema_name() == "connection_schema"

    def test_undeclared_model_without_connection_default_is_none(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), SQLiteBackend)
        assert UndeclaredSchemaModel.effective_schema_name() is None

    def test_unconfigured_model_resolves_to_none(self):
        assert UndeclaredSchemaModel.effective_schema_name() is None

    def test_explicit_backend_argument_is_consulted(self):
        DeclaredSchemaModel.configure(SQLiteInMemoryConfig(), SQLiteBackend)
        other = ConnectionDefaultBackend(connection_config=SQLiteInMemoryConfig())
        assert DeclaredSchemaModel.effective_schema_name(other) == "model_schema"
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), SQLiteBackend)
        assert UndeclaredSchemaModel.effective_schema_name(other) == "connection_schema"


class TestQuerySchemaQualification:
    def teardown_method(self):
        for model in (DeclaredSchemaModel, UndeclaredSchemaModel):
            model.__backend__ = None

    def test_declared_model_query_is_model_qualified(self):
        DeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        sql, _ = DeclaredSchemaModel.query().where(DeclaredSchemaModel.c.name == "x").to_sql()
        assert '"model_schema"."schema_items"' in sql
        assert "connection_schema" not in sql

    def test_undeclared_model_query_uses_connection_default(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        sql, _ = UndeclaredSchemaModel.query().where(UndeclaredSchemaModel.c.name == "x").to_sql()
        assert '"connection_schema"."schema_items"' in sql

    def test_undeclared_model_without_default_stays_unqualified(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), SQLiteBackend)
        sql, _ = UndeclaredSchemaModel.query().where(UndeclaredSchemaModel.c.name == "x").to_sql()
        assert '"schema_items"' in sql
        assert '."schema_items"' not in sql

    def test_async_query_uses_connection_default(self):
        try:
            asyncio.run(
                AsyncUndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), AsyncSQLiteBackend)
            )
            backend = AsyncUndeclaredSchemaModel.backend()
            backend._dialect = SchemaCapableSQLiteDialect()
            backend.get_default_schema = lambda: "connection_schema"
            sql, _ = (
                AsyncUndeclaredSchemaModel.query()
                .where(AsyncUndeclaredSchemaModel.c.name == "x")
                .to_sql()
            )
            assert '"connection_schema"."schema_items"' in sql
        finally:
            AsyncUndeclaredSchemaModel.__backend__ = None


class TestDdlSchemaQualification:
    def teardown_method(self):
        for model in (DeclaredSchemaModel, UndeclaredSchemaModel):
            model.__backend__ = None

    def test_declared_model_ddl_is_model_qualified(self):
        DeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        deriver = _TableDeriver(DeclaredSchemaModel, SchemaCapableSQLiteDialect())
        sql, _ = deriver.create_statement().to_sql()
        assert 'CREATE TABLE "model_schema"."schema_items"' in sql

    def test_undeclared_model_ddl_uses_connection_default(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        deriver = _TableDeriver(UndeclaredSchemaModel, SchemaCapableSQLiteDialect())
        sql, _ = deriver.create_statement().to_sql()
        assert 'CREATE TABLE "connection_schema"."schema_items"' in sql

    def test_undeclared_model_ddl_without_default_stays_unqualified(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), SQLiteBackend)
        deriver = _TableDeriver(UndeclaredSchemaModel, SchemaCapableSQLiteDialect())
        sql, _ = deriver.create_statement().to_sql()
        assert 'CREATE TABLE "schema_items"' in sql
        assert '."schema_items"' not in sql

    def test_drop_table_statement_uses_effective_schema(self):
        UndeclaredSchemaModel.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        deriver = _TableDeriver(UndeclaredSchemaModel, SchemaCapableSQLiteDialect())
        sql, _ = deriver.drop_statement().to_sql()
        assert 'DROP TABLE "connection_schema"."schema_items"' in sql

    def test_direct_derivation_honours_model_declaration(self):
        sql, _ = _TableDeriver(
            DeclaredSchemaModel, SchemaCapableSQLiteDialect()
        ).create_statement().to_sql()
        assert 'CREATE TABLE "model_schema"."schema_items"' in sql


class TestRelationSchemaQualification:
    def teardown_method(self):
        for model in (SchemaRelationAuthor, SchemaRelationBook):
            model.__backend__ = None

    def test_has_many_relation_query_uses_related_model_effective_schema(self):
        SchemaRelationAuthor.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        SchemaRelationBook.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        author = SchemaRelationAuthor(id=1, name="Ada")

        sql, _ = author.books_query().to_sql()

        assert 'FROM "connection_schema"."schema_relation_books"' in sql
        assert 'WHERE "connection_schema"."schema_relation_books"."author_id" = ?' in sql

    def test_belongs_to_relation_query_uses_declared_related_schema(self):
        SchemaRelationAuthor.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        SchemaRelationBook.configure(SQLiteInMemoryConfig(), ConnectionDefaultBackend)
        book = SchemaRelationBook(id=1, author_id=1, title="T")

        sql, _ = book.author_query().to_sql()

        assert 'FROM "model_schema"."schema_relation_authors"' in sql
        assert 'WHERE "model_schema"."schema_relation_authors"."id" = ?' in sql
