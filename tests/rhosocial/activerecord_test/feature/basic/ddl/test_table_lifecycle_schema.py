# tests/rhosocial/activerecord_test/feature/basic/ddl/test_table_lifecycle_schema.py
"""The per-operation CREATE / DROP / ALTER schema: identity, chain, resolution.

Offline only: Dummy and SQLite dialects, no database. The shared testsuite
contract (``feature/table_lifecycle`` and ``feature/alter_table``) asserts the
same shape per backend; this module keeps core's own CI exercising it.
"""

import pytest

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    AlterAddColumnRequest,
    AlterAddColumnSuggestion,
    AlterDropColumnRequest,
    AlterRequestBase,
    AlterStep,
    AlterStepRole,
    AlterSuggestionBase,
    AlterTableOperation,
    AlterTableProperty,
    ChangePointFallback,
    CreateTableRequest,
    DropTableRequest,
    FailurePolicy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableAdvisory,
    TableStepRole,
    resolve_alter_suggestion,
    resolve_table_suggestion,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    AlterAddColumnSuggestionSupport,
)


def test_every_alter_operation_has_one_request_class():
    by_operation = {cls.OPERATION: cls for cls in AlterRequestBase.__subclasses__()}
    assert set(by_operation) == set(AlterTableOperation)
    assert len(set(by_operation.values())) == len(AlterTableOperation)


def test_the_alter_value_derives_its_chain_from_the_steps():
    step = AlterStep(AlterStepRole.ADD_COLUMN, object(), target="code")
    answer = AlterAddColumnSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        steps=(step,),
    )
    assert answer.statements == (step.statement,)
    assert answer.step_roles == (AlterStepRole.ADD_COLUMN,)
    assert answer.is_actionable
    assert not answer.missing_data


def test_a_valued_alter_answer_needs_a_complete_chain():
    with pytest.raises(ValueError):
        AlterAddColumnSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            steps=(AlterStep(AlterStepRole.ADD_COLUMN),),
        )


def test_a_refused_alter_answer_names_a_route_and_a_reason():
    answer = AlterAddColumnSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        fallbacks=(ChangePointFallback.MIGRATION,),
        reason="the engine cannot add columns in place",
    )
    assert answer.alternatives == ()
    assert answer.fallbacks == (ChangePointFallback.MIGRATION,)


def test_the_alter_request_defaults_and_narrows_its_report_set():
    request = AlterAddColumnRequest()
    assert request.operation is AlterTableOperation.ADD_COLUMN
    assert AlterTableProperty.TRANSACTIONAL in request.requested
    narrowed = AlterAddColumnRequest(requested=(AlterTableProperty.TRANSACTIONAL,))
    assert narrowed.requested == (AlterTableProperty.TRANSACTIONAL,)
    with pytest.raises(ValueError):
        AlterAddColumnRequest(requested=("not_a_property",))


def test_the_resolution_is_keyed_by_request_class():
    dialect = DummyDialect()
    resolution = resolve_alter_suggestion(dialect, AlterAddColumnRequest())
    assert resolution.implemented is False
    assert resolution.answer is None
    with pytest.raises(TypeError):
        resolve_alter_suggestion(dialect, CreateTableRequest())
    with pytest.raises(TypeError):
        resolve_table_suggestion(dialect, "not a request")


class _AddColumnDialect(DummyDialect):
    """A dialect that implements exactly the add-column decision point."""

    def suggest_alter_add_column(self, request):
        return AlterAddColumnSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
        )


def test_a_present_protocol_resolves_to_its_typed_answer():
    dialect = _AddColumnDialect()
    assert isinstance(dialect, AlterAddColumnSuggestionSupport)
    resolution = resolve_alter_suggestion(dialect, AlterAddColumnRequest())
    assert resolution.implemented is True
    assert isinstance(resolution.answer, AlterAddColumnSuggestion)
    skipped = resolve_alter_suggestion(dialect, AlterDropColumnRequest(name="legacy"))
    assert skipped.implemented is False


class _NoDropDialect(SQLiteDialect):
    """SQLite, minus the DROP TABLE decision point."""

    def supports_drop_table(self) -> bool:
        return False


def test_a_refused_drop_carries_a_typed_alternative_and_a_reason():
    dialect = _NoDropDialect()
    answer = dialect.suggest_drop_table(DropTableRequest(table=Table(dialect, "orders")))
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.alternatives == (ChangePointFallback.MIGRATION,)
    assert answer.reason


def test_the_lifecycle_vocabulary_is_closed():
    assert set(FailurePolicy) == {
        FailurePolicy.ATOMIC,
        FailurePolicy.STOP_AND_REPORT,
        FailurePolicy.SINGLE_STATEMENT,
    }
    assert TableStepRole.TABLE in set(TableStepRole)
    assert TableAdvisory.NON_TRANSACTIONAL_CHAIN in set(TableAdvisory)
    assert issubclass(AlterAddColumnSuggestion, AlterSuggestionBase)
