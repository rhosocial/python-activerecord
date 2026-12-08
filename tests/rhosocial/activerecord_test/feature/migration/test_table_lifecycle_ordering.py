# tests/rhosocial/activerecord_test/feature/migration/test_table_lifecycle_ordering.py
"""Statement ordering of the CREATE/DROP TABLE chain.

The suggestion names the order; the derivation layer materialises it. These
tests drive real model declarations through SQLite and Dummy only -- no
database connection is opened.
"""

from typing import Optional

try:  # Python 3.8 has no typing.Annotated
    from typing import Annotated
except ImportError:  # pragma: no cover - only on 3.8
    from typing_extensions import Annotated

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    TableConstraint,
    TableForeignKeyConstraint,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    CreateTableLayoutSuggestion,
    DropTableRequest,
    FailurePolicy,
    GeneratedKeyAction,
    GeneratedKeyOrigin,
    GeneratedKeySequencePlan,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    TableAdvisory,
)
from rhosocial.activerecord.base import UseComment, UseIndex
from rhosocial.activerecord.base.derivation import (
    build_create_table_request,
    build_create_table_statements,
    build_drop_table_statement,
    build_drop_table_statements,
)
from rhosocial.activerecord.model import ActiveRecord


class PlanUser(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "plan_users"

    id: Optional[int] = None
    email: Annotated[Optional[str], UseIndex("ix_plan_users_email"), UseComment("email")] = None


class IndexedUser(ActiveRecord):
    """Index only: renderable on SQLite, so both paths can be compared as SQL."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "indexed_users"

    id: Optional[int] = None
    email: Annotated[Optional[str], UseIndex("ix_indexed_users_email")] = None


class PlanOrder(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls):
        return "plan_orders"

    id: Optional[int] = None
    user_id: int = 0
    __table_constraints__ = [
        TableConstraint(
            None,
            branch=TableForeignKeyConstraint(
                None,
                columns=["user_id"],
                references=(Table(None, "plan_users"), ["id"]),
            ),
            name="fk_plan_orders_user",
        )
    ]


class _SingleLayoutDialect(SQLiteDialect):
    """SQLite with a backend that inlines indexes/comments for this test."""

    def suggest_create_table_layout(self) -> CreateTableLayoutSuggestion:
        return CreateTableLayoutSuggestion(
            strategy="single", inline_index=True, inline_comment=True, state="actions"
        )


class _SequenceKeyDialect(SQLiteDialect):
    """SQLite with a generated key that needs a sequence object first."""

    def suggest_generated_key(self, request) -> GeneratedKeySuggestion:
        return GeneratedKeySuggestion(
            mechanism=GeneratedMechanism.SEQUENCE,
            origin=GeneratedKeyOrigin.NATIVE,
            action=GeneratedKeyAction.GENERATE,
            storage_type=request.default_type,
            sequence=GeneratedKeySequencePlan(
                create=True, name="plan_users_id_seq", owned_by="plan_users.id"
            ),
        )


class _NonTransactionalDialect(DummyDialect):
    """A backend whose DDL autocommits: the chain runs, but cannot roll back."""

    def supports_transactional_ddl(self) -> bool:
        return False


def _names(statements):
    return [type(statement).__name__ for statement in statements]


def test_split_layout_orders_index_and_comment_after_the_table():
    statements = build_create_table_statements(PlanUser, SQLiteDialect())
    assert _names(statements) == [
        "CreateTableStatement",
        "CreateIndexStatement",
        "CommentOnStatement",
    ]


def test_plan_path_matches_the_forced_split_path_byte_for_byte():
    dialect = SQLiteDialect()
    planned = build_create_table_statements(IndexedUser, dialect)
    forced = build_create_table_statements(IndexedUser, dialect, prefer_inline=False)
    assert [statement.to_sql() for statement in planned] == [
        statement.to_sql() for statement in forced
    ]


def test_plain_model_keeps_one_create_statement():
    class Plain(ActiveRecord):
        __primary_key__ = "id"

        @classmethod
        def table_name(cls):
            return "plain_users"

        id: Optional[int] = None

    dialect = SQLiteDialect()
    planned = build_create_table_statements(Plain, dialect)
    forced = build_create_table_statements(Plain, dialect, prefer_inline=False)
    assert _names(planned) == ["CreateTableStatement"]
    assert [statement.to_sql() for statement in planned] == [
        statement.to_sql() for statement in forced
    ]


def test_inline_layout_carries_the_index_inside_the_table():
    statements = build_create_table_statements(PlanUser, _SingleLayoutDialect())
    assert len(statements) == 1
    assert _names(statements) == ["CreateTableStatement"]
    assert statements[0].indexes


def test_sequence_object_precedes_the_table():
    statements = build_create_table_statements(PlanUser, _SequenceKeyDialect())
    names = _names(statements)
    assert names[0] == "CreateSequenceStatement"
    assert names[1] == "CreateTableStatement"
    assert statements[0].sequence.name == "plan_users_id_seq"


def test_foreign_key_is_added_after_the_table_on_dummy():
    statements = build_create_table_statements(PlanOrder, DummyDialect())
    names = _names(statements)
    assert names[0] == "CreateTableStatement"
    assert names[-1] == "AlterTableStatement"
    create = statements[0]
    assert not any(
        isinstance(constraint.branch, TableForeignKeyConstraint)
        for constraint in create.table_constraints
    )
    action = statements[-1].action
    assert isinstance(action.constraint.branch, TableForeignKeyConstraint)


def test_drop_chain_puts_the_table_before_external_sequences():
    chain = build_drop_table_statements(
        PlanUser, SQLiteDialect(), external_sequences=("plan_users_id_seq",)
    )
    assert _names(chain) == ["DropTableStatement", "DropSequenceStatement"]


def test_drop_without_facts_is_the_single_statement():
    dialect = SQLiteDialect()
    expected = build_drop_table_statement(PlanUser, dialect)
    chain = build_drop_table_statements(PlanUser, dialect)
    assert len(chain) == 1
    assert chain[0].to_sql() == expected.to_sql()


def test_non_transactional_chain_still_builds_every_statement():
    dialect = _NonTransactionalDialect()
    statements = build_create_table_statements(PlanOrder, dialect)
    assert _names(statements) == ["CreateTableStatement", "AlterTableStatement"]
    answer = dialect.suggest_create_table(build_create_table_request(PlanOrder, dialect))
    assert TableAdvisory.NON_TRANSACTIONAL_CHAIN in answer.advisories
    assert answer.failure_policy is FailurePolicy.STOP_AND_REPORT


def test_materialised_plan_steps_match_the_derived_chain():
    dialect = SQLiteDialect()
    answer = dialect.suggest_create_table(
        build_create_table_request(IndexedUser, dialect)
    )
    materialised = [step.statement for step in answer.steps if step.statement is not None]
    derived = build_create_table_statements(IndexedUser, dialect)
    assert [statement.to_sql() for statement in materialised] == [
        statement.to_sql() for statement in derived[1:]
    ]


def test_drop_chain_drops_dependent_constraint_before_the_table():
    chain = build_drop_table_statements(
        PlanOrder,
        DummyDialect(),
        inbound_foreign_keys=("plan_orders.fk_plan_orders_user",),
    )
    assert _names(chain) == ["AlterTableStatement", "DropTableStatement"]
    sql, params = chain[0].to_sql()
    assert sql == 'ALTER TABLE "plan_orders" DROP CONSTRAINT "fk_plan_orders_user"'
    assert params == ()


def test_owned_sequence_is_reported_not_dropped():
    dialect = DummyDialect()
    chain = build_drop_table_statements(
        PlanUser, dialect, owned_sequences=("plan_users_id_seq",)
    )
    assert _names(chain) == ["DropTableStatement"]
    answer = dialect.suggest_drop_table(
        DropTableRequest(
            table=Table(dialect, "plan_users"), owned_sequences=("plan_users_id_seq",)
        )
    )
    assert answer.sequence_dispositions[0][1].value == "kept"
