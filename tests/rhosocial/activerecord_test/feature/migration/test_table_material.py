# tests/rhosocial/activerecord_test/feature/migration/test_table_material.py
"""The declaration material a model hands to planning, read on its own.

A model exposes its table facts individually -- name, schema, comments, field
definitions, indexes, constraints, partition, options -- and two aggregates
that planning actually consumes: the facts-only ``CreateTableRequest`` and the
typed column definitions.  None of these opens a database or renders SQL.
"""

from typing import Optional

try:  # Python 3.8 has no typing.Annotated
    from typing import Annotated
except ImportError:  # pragma: no cover - only on 3.8
    from typing_extensions import Annotated

from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    CreateTableOptions,
    TableCommentClause,
)
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.suggestion import CreateTableRequest
from rhosocial.activerecord.base import UseComment, UseIndex
from rhosocial.activerecord.model import ActiveRecord


class MaterialUser(ActiveRecord):
    """One index, one column comment, one table comment."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "material_users"

    @classmethod
    def table_options(cls):
        return CreateTableOptions(None, comment=TableCommentClause(None, "material table"))

    id: Optional[int] = None
    name: Annotated[str, UseComment("display name"), UseIndex("ix_material_users_name")]
    email: Optional[str] = None


def _sqlite_backend() -> SQLiteBackend:
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    return backend


def test_identity_and_comment_accessors_are_individually_callable():
    assert MaterialUser.table_name() == "material_users"
    assert MaterialUser.primary_key_columns() == ("id",)
    assert MaterialUser.column_comment("name") == "display name"
    assert MaterialUser.table_comment() == "material table"


def test_a_model_without_a_table_comment_answers_none():
    class Plain(ActiveRecord):
        __primary_key__ = "id"

        @classmethod
        def table_name(cls) -> str:
            return "material_plain"

        id: Optional[int] = None

    assert Plain.table_comment() is None


def test_create_table_request_is_the_declaration_material():
    backend = _sqlite_backend()
    try:
        request = MaterialUser.migrator(backend=backend).create_request()

        assert isinstance(request, CreateTableRequest)
        assert request.table.name == "material_users"
        assert [column.name for column in request.columns] == ["id", "name", "email"]
        assert request.primary_key is not None
        assert [shape.name for shape in request.indexes] == ["ix_material_users_name"]
        assert request.comments.table_text == "material table"
        assert request.comments.column_texts == ("display name",)
        assert request.table_options is not None
    finally:
        backend.disconnect()


def test_column_definitions_are_individually_callable():
    backend = _sqlite_backend()
    try:
        columns = MaterialUser.migrator(backend=backend).column_definitions()

        assert columns
        assert all(isinstance(column, ColumnDefinition) for column in columns)
        assert [column.name for column in columns] == ["id", "name", "email"]
    finally:
        backend.disconnect()


def test_the_aggregates_come_from_the_same_declaration():
    """The request, the columns and the plan must not disagree."""
    backend = _sqlite_backend()
    try:
        request = MaterialUser.migrator(backend=backend).create_request()
        plan = MaterialUser.migrator(backend=backend).create_table_plan()

        assert plan.table_name == request.table.name
        assert len(plan.statements) >= 1
        assert plan.step_roles[0].value == "table"
    finally:
        backend.disconnect()
