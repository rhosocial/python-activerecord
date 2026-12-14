# tests/rhosocial/activerecord_test/feature/backend/core/test_explain_format_values.py
"""The EXPLAIN-format request, answer and resolution values.

These are core's own unit tests: they pin the shared vocabulary and the
invariants that make a half-answer impossible. The cross-backend contract lives
in the testsuite; the Dummy bridge runs it here.
"""

import dataclasses
import inspect

import pytest

from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import (
    ExplainFormat,
    ExplainFormatRequest,
    ExplainFormatResolution,
    ExplainFormatSuggestion,
    ExplainPlanMode,
    ExplainProperty,
    ExplainQueryKind,
    ExplainTableFact,
    SuggestionAnswerStatus,
    SuggestionValueState,
    resolve_explain_format_suggestion,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    ExplainFormatSuggestionSupport,
)


def _valued(fmt=ExplainFormat.JSON):
    return ExplainFormatSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        format=fmt,
    )


def _requested_properties():
    return (
        ExplainProperty.FORMAT,
        ExplainProperty.ANALYZE,
        ExplainProperty.ACTUAL_PLAN,
        ExplainProperty.PARTITION_PRUNING,
    )


class TestExplainFormatRequest:
    def test_the_default_request_is_a_select_with_an_estimated_plan(self):
        request = ExplainFormatRequest()
        assert request.query_kind is ExplainQueryKind.SELECT
        assert request.plan_mode is ExplainPlanMode.ESTIMATED
        assert request.analyze is False
        assert request.tables == ()
        assert request.preferred is None
        assert request.strict is False
        assert request.requested == ()

    def test_the_protocol_takes_one_named_request(self):
        signature = inspect.signature(ExplainFormatSuggestionSupport.suggest_explain_format)
        assert list(signature.parameters) == ["self", "request"]
        assert signature.parameters["request"].default == ExplainFormatRequest()

    def test_there_is_one_format_vocabulary(self):
        from rhosocial.activerecord.backend.expression.statements import (
            ExplainFormat as ExpressionExplainFormat,
        )

        assert ExplainFormat is ExpressionExplainFormat

    def test_an_actual_plan_without_analyze_is_a_contradiction(self):
        with pytest.raises(ValueError):
            ExplainFormatRequest(plan_mode=ExplainPlanMode.ACTUAL)

    def test_analyze_without_an_actual_plan_is_a_contradiction(self):
        with pytest.raises(ValueError):
            ExplainFormatRequest(analyze=True)

    def test_actual_and_analyze_are_one_fact(self):
        request = ExplainFormatRequest(analyze=True, plan_mode=ExplainPlanMode.ACTUAL)
        assert request.analyze is True
        assert request.plan_mode is ExplainPlanMode.ACTUAL

    def test_the_request_is_frozen(self):
        request = ExplainFormatRequest()
        with pytest.raises(dataclasses.FrozenInstanceError):
            request.analyze = True


class TestExplainFormatSuggestion:
    def test_a_valued_answer_names_its_format(self):
        answer = _valued()
        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.format is ExplainFormat.JSON
        assert answer.alternatives == ()

    def test_a_refusal_names_alternatives_and_no_format(self):
        answer = ExplainFormatSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=(ExplainFormat.TEXT,),
            reason="JSON is not available",
        )
        assert answer.format is None
        assert answer.alternatives == (ExplainFormat.TEXT,)

    def test_the_fields_are_the_serialized_contract(self):
        assert [field.name for field in dataclasses.fields(ExplainFormatSuggestion)] == [
            "status",
            "state",
            "format",
            "alternatives",
            "reason",
            "property_reports",
        ]

    @pytest.mark.parametrize(
        "kwargs",
        [
            # valued without a format
            dict(status=SuggestionAnswerStatus.SATISFIED, state=SuggestionValueState.VALUED),
            # a format outside the valued state
            dict(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.ABSENT,
                format=ExplainFormat.JSON,
            ),
            # a refusal with no alternative
            dict(status=SuggestionAnswerStatus.REFUSED, state=SuggestionValueState.ABSENT),
            # a refusal carrying a format
            dict(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                format=ExplainFormat.JSON,
                alternatives=(ExplainFormat.TEXT,),
            ),
            # a refusal in a valued state
            dict(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.VALUED,
                format=ExplainFormat.JSON,
                alternatives=(ExplainFormat.TEXT,),
            ),
            # the chosen format repeated as an alternative
            dict(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(ExplainFormat.TEXT,),
                format=ExplainFormat.TEXT,
            ),
            # a satisfied valued answer with alternatives
            dict(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                format=ExplainFormat.JSON,
                alternatives=(ExplainFormat.TEXT,),
            ),
        ],
    )
    def test_contradictions_are_rejected(self, kwargs):
        with pytest.raises(ValueError):
            ExplainFormatSuggestion(**kwargs)

    def test_the_vocabulary_is_closed(self):
        with pytest.raises(ValueError):
            _valued(fmt="JSON")


class TestExplainFormatResolution:
    def test_a_structural_skip_carries_no_answer(self):
        resolution = ExplainFormatResolution(implemented=False)
        assert resolution.answer is None

    def test_an_implemented_resolution_carries_an_answer(self):
        with pytest.raises(ValueError):
            ExplainFormatResolution(implemented=True)
        with pytest.raises(ValueError):
            ExplainFormatResolution(implemented=False, answer=_valued())

    def test_the_dummy_resolves_to_its_answer(self):
        resolution = resolve_explain_format_suggestion(DummyDialect(), ExplainFormatRequest())
        assert resolution.implemented is True
        assert resolution.answer == _valued()

    def test_a_plain_object_is_a_structural_skip(self):
        resolution = resolve_explain_format_suggestion(object(), ExplainFormatRequest())
        assert resolution.implemented is False
        assert resolution.answer is None

    def test_a_malformed_answer_is_rejected(self, monkeypatch):
        dialect = DummyDialect()
        monkeypatch.setattr(dialect, "suggest_explain_format", lambda request: object())
        with pytest.raises(TypeError):
            resolve_explain_format_suggestion(dialect, ExplainFormatRequest())


class TestDummyExplainFormatSuggestion:
    def test_the_default_answer_is_json(self):
        answer = DummyDialect().suggest_explain_format()
        assert answer.format is ExplainFormat.JSON

    def test_a_preference_is_honoured(self):
        answer = DummyDialect().suggest_explain_format(
            ExplainFormatRequest(preferred=ExplainFormat.XML, strict=True)
        )
        assert answer.format is ExplainFormat.XML

    def test_every_requested_property_is_reported(self):
        request = ExplainFormatRequest(
            analyze=True,
            plan_mode=ExplainPlanMode.ACTUAL,
            tables=(ExplainTableFact(name="orders", partitioned=True, partition_count=4),),
            requested=_requested_properties(),
        )
        answer = DummyDialect().suggest_explain_format(request)
        reports = {report.name: report for report in answer.property_reports}
        assert set(reports) == {property_.value for property_ in request.requested}
        assert all(report.honoured for report in reports.values())

    def test_unrequested_properties_are_not_reported(self):
        assert DummyDialect().suggest_explain_format().property_reports == ()

    def test_an_estimated_plan_does_not_claim_analyze(self):
        request = ExplainFormatRequest(requested=_requested_properties())
        reports = {
            report.name: report
            for report in DummyDialect().suggest_explain_format(request).property_reports
        }
        assert reports[ExplainProperty.FORMAT.value].honoured is True
        assert reports[ExplainProperty.ANALYZE.value].honoured is False
        assert reports[ExplainProperty.ACTUAL_PLAN.value].honoured is False

    def test_table_facts_do_not_change_the_format(self):
        dialect = DummyDialect()
        plain = dialect.suggest_explain_format()
        with_tables = dialect.suggest_explain_format(
            ExplainFormatRequest(tables=(ExplainTableFact(name="orders", partitioned=True),))
        )
        assert plain.format is with_tables.format
        assert plain.alternatives == with_tables.alternatives
