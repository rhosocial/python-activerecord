# tests/rhosocial/activerecord_test/feature/basic/ddl/test_ddl_derivation_contract.py
"""Contract tests for ModelDDLDeclaration -> statement derivation."""

try:  # Python 3.8 has no typing.Annotated
    from typing import Annotated, Optional
except ImportError:  # pragma: no cover - only on 3.8
    from typing import Optional

    from typing_extensions import Annotated

import pytest

from rhosocial.activerecord.base import (
    IdentityAttribute,
    UseColumnAttributes,
    UseComment,
    UseConstraint,
    UseIndex,
    UseSqlType,
)
from rhosocial.activerecord.base.derivation import TableDeriver
from rhosocial.activerecord.backend.expression import ColumnUniqueConstraint
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.model import ActiveRecord


class DerivedUser(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "derived_users"

    id: Annotated[
        Optional[int],
        UseSqlType(IntegerType()),
        UseColumnAttributes(IdentityAttribute()),
    ] = None
    name: Annotated[
        str,
        UseSqlType(VarCharType(length=128)),
        UseConstraint(ColumnUniqueConstraint),
        UseComment("display name"),
    ]
    email: Annotated[
        Optional[str],
        UseSqlType(VarCharType(length=255)),
        UseIndex("ix_derived_users_email"),
    ] = None


DIALECT = SQLiteDialect()


def test_create_table_uses_declared_columns_and_identity():
    statement = TableDeriver(DerivedUser, DIALECT).create_statement()
    sql, _ = statement.to_sql()
    assert "AUTOINCREMENT" in sql
    assert "UNIQUE" in sql
    assert '"name"' in sql


def test_column_order_is_owned_by_the_caller():
    statement = TableDeriver(DerivedUser, DIALECT).create_statement(
        column_order=["id", "name", "email"]
    )
    sql, _ = statement.to_sql()
    assert sql.index('"id"') < sql.index('"name"') < sql.index('"email"')


def test_column_order_must_cover_every_column():
    with pytest.raises(ValueError, match="missing column"):
        TableDeriver(DerivedUser, DIALECT).create_statement(column_order=["id", "name"])


def test_indexes_and_comments_are_separate_by_default():
    manager = TableDeriver(DerivedUser, DIALECT)
    indexes = manager.create_index_statements()
    assert len(indexes) == 1
    assert "CREATE INDEX" in indexes[0].to_sql()[0]

    comments = manager.comment_statements()
    assert len(comments) == 1
    assert comments[0].comment == "display name"


def test_drop_statement_honours_if_exists():
    sql, _ = TableDeriver(DerivedUser, DIALECT).drop_statement(if_exists=True).to_sql()
    assert "IF EXISTS" in sql


def test_drop_statement_carries_dependency_flags():
    from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect

    stmt = TableDeriver(DerivedUser, DummyDialect()).drop_statement(if_exists=True, cascade=True)
    assert stmt.if_exists is True
    assert stmt.cascade is True
    assert stmt.restrict is False
    assert stmt.purge is False


def test_drop_statement_rejects_cascade_and_restrict_together():
    import pytest

    from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect

    with pytest.raises(ValueError):
        TableDeriver(DerivedUser, DummyDialect()).drop_statement(cascade=True, restrict=True)


def test_table_lifecycle_runs_the_full_chain_on_the_configured_backend():
    config = SQLiteConnectionConfig(database=":memory:")
    DerivedUser.configure(config, SQLiteBackend)
    backend = DerivedUser.backend()
    deriver = TableDeriver(DerivedUser, backend.dialect)
    try:
        from rhosocial.activerecord.base.ddl_execution import TableDDLExecutor

        result = TableDDLExecutor(backend).execute(deriver.create_plan())
        # The chain, not one statement: CREATE TABLE plus its standalone index.
        assert result.operation.value == "create"
        assert result.count >= 2
        rows = (
            backend.execute(
                "SELECT type, name FROM sqlite_master",
                options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
            ).data
            or []
        )
        names = {row["name"] for row in rows}
        assert "derived_users" in names
        assert "ix_derived_users_email" in names

        dropped = TableDDLExecutor(backend).execute(deriver.drop_plan(if_exists=True))
        assert dropped.operation.value == "drop"
        rows = (
            backend.execute(
                "SELECT type, name FROM sqlite_master",
                options=ExecutionOptions(stmt_type=StatementType.SELECT, process_result_set=True),
            ).data
            or []
        )
        names = {row["name"] for row in rows}
        assert "derived_users" not in names
        assert "ix_derived_users_email" not in names
    finally:
        DerivedUser.__backend__ = None


class DerivedChild(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "derived_children"

    @classmethod
    def table_inherits(cls):
        return ["derived_users"]

    id: Annotated[Optional[int], UseSqlType(IntegerType())] = None


def test_derived_table_inherits_are_catalogue_objects():
    statement = TableDeriver(DerivedChild, DIALECT).create_statement()

    assert [parent.name for parent in statement.inherits] == ["derived_users"]
    assert all(isinstance(parent, Table) for parent in statement.inherits)
