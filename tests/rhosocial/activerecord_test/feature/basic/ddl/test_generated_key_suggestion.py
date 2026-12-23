# tests/rhosocial/activerecord_test/feature/basic/ddl/test_generated_key_suggestion.py
"""The generated-key suggestion: shape, preference and refusal behaviour."""

import dataclasses

import pytest

from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.impl.sqlite.expression.query_parts.auto_increment import (
    SQLiteAutoIncrementClause,
)
from rhosocial.activerecord.backend.suggestion.definitions import (
    GeneratedKeyAction,
    GeneratedKeyOptions,
    GeneratedKeyOrigin,
    GeneratedKeyPreference,
    GeneratedKeyRequest,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    SuggestionAnswerStatus,
    SuggestionValueState,
    accepted_option_values,
    option_reports,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    GeneratedKeySuggestionSupport,
)


def _request(preference=GeneratedKeyPreference.ANY, options=None) -> GeneratedKeyRequest:
    return GeneratedKeyRequest(
        default_type=IntegerType(),
        preference=preference,
        options=options or GeneratedKeyOptions(),
    )


class TestOptionHelpers:
    def test_reports_only_requested_options(self):
        reports = option_reports(
            GeneratedKeyOptions(),
            {"start": True, "cycle": True},
            "IDENTITY",
        )
        assert reports == ()

    def test_an_unaccepted_option_is_reported_refused(self):
        reports = option_reports(
            GeneratedKeyOptions(start=5, cycle=False),
            {"start": False, "cycle": True},
            "IDENTITY",
        )
        by_name = {report.name: report for report in reports}
        assert by_name["start"].honoured is False
        assert by_name["cycle"].honoured is True

    def test_accepted_cycle_false_becomes_no_cycle(self):
        values = accepted_option_values(
            GeneratedKeyOptions(cycle=False),
            {"cycle": True},
        )
        assert values == {"no_cycle": True}

    def test_accepted_cycle_true_becomes_cycle(self):
        values = accepted_option_values(
            GeneratedKeyOptions(cycle=True),
            {"cycle": True},
        )
        assert values == {"cycle": True}


class TestDefinitionShape:
    def test_request_and_answer_are_frozen(self):
        assert dataclasses.is_dataclass(GeneratedKeyRequest)
        assert GeneratedKeyRequest.__dataclass_params__.frozen
        assert dataclasses.is_dataclass(GeneratedKeySuggestion)
        assert GeneratedKeySuggestion.__dataclass_params__.frozen

    def test_the_answer_enums_are_the_shared_vocabulary(self):
        assert set(GeneratedKeyPreference) == {
            GeneratedKeyPreference.ANY,
            GeneratedKeyPreference.AUTO_INCREMENT,
            GeneratedKeyPreference.IDENTITY,
            GeneratedKeyPreference.SERIAL,
            GeneratedKeyPreference.SEQUENCE,
        }
        assert GeneratedMechanism.NONE.value == "none"
        assert GeneratedKeyAction.GENERATE.value == "generate"

    def test_an_unsupported_answer_cannot_carry_a_clause(self):
        with pytest.raises(ValueError):
            GeneratedKeySuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.ABSENT,
                mechanism=GeneratedMechanism.AUTO_INCREMENT,
                origin=GeneratedKeyOrigin.ABSENT,
                action=GeneratedKeyAction.UNSUPPORTED,
            )


class TestSQLiteAnswer:
    def test_both_implement_the_protocol(self):
        assert isinstance(SQLiteDialect(version=(3, 40, 0)), GeneratedKeySuggestionSupport)
        assert isinstance(DummyDialect(), GeneratedKeySuggestionSupport)

    def test_any_answers_the_rowid_alias_clause(self):
        dialect = SQLiteDialect(version=(3, 40, 0))
        answer = dialect.suggest_generated_key(_request())
        assert answer.mechanism is GeneratedMechanism.AUTO_INCREMENT
        assert answer.origin is GeneratedKeyOrigin.NATIVE
        assert answer.action is GeneratedKeyAction.GENERATE
        assert isinstance(answer.clause, SQLiteAutoIncrementClause)

    def test_auto_increment_is_the_same_answer(self):
        dialect = SQLiteDialect(version=(3, 40, 0))
        answer = dialect.suggest_generated_key(
            _request(GeneratedKeyPreference.AUTO_INCREMENT)
        )
        assert answer.action is GeneratedKeyAction.GENERATE
        assert answer.storage_type is not None

    @pytest.mark.parametrize(
        "preference",
        (
            GeneratedKeyPreference.IDENTITY,
            GeneratedKeyPreference.SERIAL,
            GeneratedKeyPreference.SEQUENCE,
        ),
    )
    def test_a_mechanism_sqlite_lacks_is_refused_with_alternatives(self, preference):
        dialect = SQLiteDialect(version=(3, 40, 0))
        answer = dialect.suggest_generated_key(_request(preference))
        assert answer.action is GeneratedKeyAction.UNSUPPORTED
        assert answer.mechanism is GeneratedMechanism.NONE
        assert GeneratedMechanism.AUTO_INCREMENT in answer.alternatives
        assert answer.clause is None
        assert preference.value in answer.reason

    def test_options_are_reported_not_dropped(self):
        dialect = SQLiteDialect(version=(3, 40, 0))
        answer = dialect.suggest_generated_key(
            _request(options=GeneratedKeyOptions(start=5, increment=2))
        )
        names = {report.name for report in answer.options}
        assert names == {"start", "increment"}
        assert all(report.honoured is False for report in answer.options)


class TestDummyAnswer:
    def test_dummy_declines_with_no_action(self):
        answer = DummyDialect().suggest_generated_key(_request())
        assert answer.action is GeneratedKeyAction.NO_ACTION
        assert answer.mechanism is GeneratedMechanism.NONE
        assert answer.clause is None
