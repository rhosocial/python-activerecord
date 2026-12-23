# tests/rhosocial/activerecord_test/feature/basic/ddl/test_table_lifecycle_plan.py
"""The CREATE/DROP TABLE suggestion plan: roles, order, advisories.

Offline only: SQLite and Dummy, plus two local dialect variants that change one
answer each (a single-statement layout and a sequence-backed generated key) so
the ordering rules can be exercised without a database.
"""

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    IndexDefinition,
    TableConstraint,
    TableForeignKeyConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    CommentShape,
    ConstraintKind,
    ConstraintShape,
    CreateTableLayoutStrategy,
    CreateTableLayoutSuggestion,
    CreateTableRequest,
    DropTableRequest,
    FailurePolicy,
    GeneratedKeyAction,
    GeneratedKeyOrigin,
    GeneratedKeyRequest,
    GeneratedKeySequencePlan,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    IndexShape,
    SequenceDisposition,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableAdvisory,
    TableStep,
    TableStepRole,
    failure_policy,
)


class _SingleLayoutDialect(DummyDialect):
    """A backend that inlines indexes and comments into CREATE TABLE."""

    def suggest_create_table_layout(self) -> CreateTableLayoutSuggestion:
        return CreateTableLayoutSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=CreateTableLayoutStrategy.SINGLE,
            inline_index=True,
            inline_comment=True,
        )


class _SequenceKeyDialect(DummyDialect):
    """A backend whose generated key needs a sequence object first."""

    def suggest_generated_key(self, request) -> GeneratedKeySuggestion:
        return GeneratedKeySuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            mechanism=GeneratedMechanism.SEQUENCE,
            origin=GeneratedKeyOrigin.NATIVE,
            action=GeneratedKeyAction.GENERATE,
            storage_type=request.default_type,
            sequence=GeneratedKeySequencePlan(create=True, name="demo_id_seq", owned_by="demo.id"),
        )


class _NonTransactionalDialect(DummyDialect):
    """A backend whose DDL autocommits, so a chain cannot roll back."""

    def supports_transactional_ddl(self) -> bool:
        return False


class _SplitCommentDialect(DummyDialect):
    """A backend that emits comments as separate statements."""

    def supports_table_comment(self) -> bool:
        return False


def _table(dialect):
    return Table(dialect, "orders")


def _generated_key_request():
    return GeneratedKeyRequest(default_type=IntegerType())


class TestRequestShape:
    def test_new_facts_are_optional(self):
        dialect = SQLiteDialect()
        create = CreateTableRequest(table=_table(dialect))
        assert create.table_kind.value == "regular"
        assert create.columns == ()
        assert create.indexes == ()
        assert create.constraints == ()
        assert create.comments == CommentShape()
        assert create.generated_key is None
        drop = DropTableRequest(table=_table(dialect))
        assert drop.inbound_foreign_keys == ()
        assert drop.owned_sequences == ()
        assert drop.external_sequences == ()
        assert drop.if_exists is False

    def test_step_is_frozen_and_normalises_its_role(self):
        step = TableStep(role="table")
        assert step.role is TableStepRole.TABLE
        assert step.statement is None


class TestCreatePlan:
    def test_split_layout_orders_indexes_after_the_table(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
                comments=CommentShape(table=True, columns=("number",)),
            )
        )
        assert answer.steps
        # SQLite has no COMMENT ON: the role is absent from its plan instead of
        # becoming a statement the dialect cannot render.
        assert answer.step_roles == (TableStepRole.TABLE, TableStepRole.INDEX)
        assert answer.inline is False
        assert answer.layout.strategy == "split"

    def test_backend_with_comment_mechanism_orders_them_after_the_indexes(self):
        dialect = DummyDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
                comments=CommentShape(table=True, columns=("number",)),
            )
        )
        assert answer.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.INDEX,
        )

    def test_inline_layout_is_one_table_step(self):
        dialect = _SingleLayoutDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
            )
        )
        assert answer.step_roles == (TableStepRole.TABLE,)
        assert answer.inline is True

    def test_sequence_step_comes_first(self):
        dialect = _SequenceKeyDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(table=_table(dialect), generated_key=_generated_key_request())
        )
        assert answer.step_roles[0] is TableStepRole.GENERATED_KEY_OBJECT
        assert answer.step_roles[1] is TableStepRole.TABLE
        assert answer.steps[0].statement is not None

    def test_foreign_key_step_is_last(self):
        dialect = DummyDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                constraints=(
                    ConstraintShape(kind=ConstraintKind.UNIQUE, name="uq_orders_no"),
                    ConstraintShape(
                        kind=ConstraintKind.FOREIGN_KEY,
                        name="fk_orders_user",
                        columns=("user_id",),
                        references="users(id)",
                    ),
                ),
            )
        )
        assert answer.step_roles[-1] is TableStepRole.CONSTRAINT
        assert answer.steps[-1].role is TableStepRole.CONSTRAINT

    def test_sqlite_keeps_foreign_keys_inline(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                constraints=(
                    ConstraintShape(kind=ConstraintKind.FOREIGN_KEY, name="fk_orders_user"),
                ),
            )
        )
        assert TableStepRole.CONSTRAINT not in answer.step_roles

    def test_plain_request_keeps_the_historical_answer(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_create_table(CreateTableRequest(table=_table(dialect)))
        assert answer.state.value == "absorbed"
        assert answer.inline is True
        assert answer.statements == ()
        assert answer.steps == ()


class TestDropPlan:
    def test_drop_is_the_reverse_of_create(self):
        dialect = DummyDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                inbound_foreign_keys=("order_items.order_id",),
                owned_sequences=("orders_id_seq",),
                external_sequences=("orders_audit_seq",),
            )
        )
        assert answer.step_roles == (
            TableStepRole.DEPENDENT_CONSTRAINT,
            TableStepRole.TABLE,
            TableStepRole.SEQUENCE,
        )
        assert answer.steps[0].target == "order_items.order_id"
        assert answer.steps[-1].target == "orders_audit_seq"
        # The owned sequence is reported, not dropped: the engine takes it
        # with the table.
        assert answer.owned_sequences == ("orders_id_seq",)
        assert answer.inline is False

    def test_plain_request_keeps_the_historical_answer(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_drop_table(DropTableRequest(table=_table(dialect)))
        assert answer.state.value == "valued"
        assert answer.inline is True
        assert answer.steps == ()
        assert len(answer.statements) == 1


class TestAdvisory:
    def test_non_transactional_chain_still_runs_and_warns(self):
        dialect = _NonTransactionalDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                inbound_foreign_keys=("order_items.order_id",),
                external_sequences=("orders_audit_seq",),
            )
        )
        assert answer.status.value == "satisfied"
        assert answer.state.value == "valued"
        assert len(answer.steps) == 3
        assert answer.failure_policy is FailurePolicy.STOP_AND_REPORT
        assert TableAdvisory.NON_TRANSACTIONAL_CHAIN in answer.advisories
        assert TableAdvisory.EXTERNAL_INTERFERENCE in answer.advisories
        assert TableAdvisory.NO_SUCCESS_GUARANTEE in answer.advisories
        # The chain is still executable.
        assert answer.statements

    def test_transactional_chain_promises_atomicity(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
            )
        )
        assert answer.failure_policy is FailurePolicy.ATOMIC
        assert answer.advisories == ()

    def test_policy_vocabulary(self):
        assert failure_policy(True, 3) is FailurePolicy.ATOMIC
        assert failure_policy(False, 1) is FailurePolicy.SINGLE_STATEMENT
        assert failure_policy(False, 2) is FailurePolicy.STOP_AND_REPORT


class TestMaterialisedCreateSteps:
    def test_index_step_carries_the_declaration_statement(self):
        dialect = DummyDialect()
        declaration = IndexDefinition(dialect, name="ix_orders_no", columns=["number"], unique=True)
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(
                    IndexShape(
                        name="ix_orders_no",
                        columns=("number",),
                        unique=True,
                        declaration=declaration,
                    ),
                ),
            )
        )
        assert answer.step_roles == (TableStepRole.TABLE, TableStepRole.INDEX)
        assert len(answer.step_statements) == 1
        assert answer.steps[-1].statement.to_sql() == (
            'CREATE UNIQUE INDEX "ix_orders_no" ON "orders" ("number")',
            (),
        )

    def test_comment_steps_carry_their_statements(self):
        dialect = _SplitCommentDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                comments=CommentShape(
                    table=True,
                    columns=("number",),
                    table_text="orders table",
                    column_texts=("number comment",),
                ),
            )
        )
        assert answer.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.COMMENT,
            TableStepRole.COMMENT,
        )
        assert answer.steps[1].statement.to_sql() == (
            "COMMENT ON TABLE \"orders\" IS 'orders table'",
            (),
        )
        assert answer.steps[2].statement.to_sql() == (
            'COMMENT ON COLUMN "orders"."number" IS \'number comment\'',
            (),
        )

    def test_constraint_step_carries_the_alter_statement(self):
        dialect = DummyDialect()
        declaration = TableConstraint(
            dialect,
            branch=TableForeignKeyConstraint(
                dialect,
                columns=["user_id"],
                references=(Table(dialect, "users"), ["id"]),
            ),
            name="fk_orders_user",
        )
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                constraints=(
                    ConstraintShape(
                        kind=ConstraintKind.FOREIGN_KEY,
                        name="fk_orders_user",
                        declaration=declaration,
                    ),
                ),
            )
        )
        assert answer.step_roles[-1] is TableStepRole.CONSTRAINT
        sql, params = answer.steps[-1].statement.to_sql()
        assert "ADD CONSTRAINT" in sql
        assert '"fk_orders_user"' in sql
        assert "FOREIGN KEY" in sql
        assert params == ()

    def test_shape_only_request_keeps_placeholder_steps(self):
        dialect = DummyDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
            )
        )
        assert answer.step_roles == (TableStepRole.TABLE, TableStepRole.INDEX)
        assert all(step.statement is None for step in answer.steps)

    def test_missing_comment_text_is_not_a_clear_comment(self):
        dialect = _SplitCommentDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                comments=CommentShape(table=True, columns=("number",)),
            )
        )
        assert answer.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.COMMENT,
            TableStepRole.COMMENT,
        )
        assert all(step.statement is None for step in answer.steps[1:])


class TestDropDependents:
    def test_dependent_constraint_statement_precedes_the_table(self):
        dialect = DummyDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                inbound_foreign_keys=("order_items.order_id",),
            )
        )
        assert answer.step_roles == (
            TableStepRole.DEPENDENT_CONSTRAINT,
            TableStepRole.TABLE,
        )
        dependent = answer.steps[0]
        assert dependent.target == "order_items.order_id"
        assert dependent.statement.to_sql() == (
            'ALTER TABLE "order_items" DROP CONSTRAINT "order_id"',
            (),
        )
        assert [type(item).__name__ for item in answer.statements] == [
            "AlterTableStatement",
            "DropTableStatement",
        ]

    def test_engine_without_drop_constraint_keeps_the_named_step_only(self):
        dialect = SQLiteDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                inbound_foreign_keys=("order_items.order_id",),
            )
        )
        assert answer.steps[0].role is TableStepRole.DEPENDENT_CONSTRAINT
        assert answer.steps[0].target == "order_items.order_id"
        assert answer.steps[0].statement is None
        assert [type(item).__name__ for item in answer.statements] == ["DropTableStatement"]


class TestSequenceDisposition:
    def test_owned_sequence_is_kept_when_the_engine_does_not_drop_it(self):
        dialect = DummyDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(table=_table(dialect), owned_sequences=("orders_id_seq",))
        )
        assert answer.sequence_dispositions == (("orders_id_seq", SequenceDisposition.KEPT),)

    def test_owned_sequence_is_dropped_with_the_table_when_the_engine_does(self):
        class _OwnedDropDialect(DummyDialect):
            def drops_owned_sequence_with_table(self) -> bool:
                return True

        dialect = _OwnedDropDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(table=_table(dialect), owned_sequences=("orders_id_seq",))
        )
        assert answer.sequence_dispositions == (
            ("orders_id_seq", SequenceDisposition.DROPPED_WITH_TABLE),
        )

    def test_external_sequence_is_left_to_its_owner(self):
        dialect = DummyDialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(table=_table(dialect), external_sequences=("orders_audit_seq",))
        )
        assert answer.sequence_dispositions == (
            ("orders_audit_seq", SequenceDisposition.EXTERNAL_OWNER),
        )
        assert answer.step_roles == (TableStepRole.TABLE, TableStepRole.SEQUENCE)

    def test_dispositions_do_not_change_a_plain_drop(self):
        dialect = DummyDialect()
        answer = dialect.suggest_drop_table(DropTableRequest(table=_table(dialect)))
        assert answer.sequence_dispositions == ()
        assert answer.steps == ()
        assert len(answer.statements) == 1
