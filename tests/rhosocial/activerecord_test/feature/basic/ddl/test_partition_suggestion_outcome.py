# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_suggestion_outcome.py
"""The resolution layer and the canonical value vocabulary stay distinct."""

import pytest

from support.partition_requests import request_for

from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionFallback,
    PartitionMaintenanceSuggestion,
    PartitionOperation,
    PartitionProperty,
    PartitionPropertyReport,
    PartitionRequest,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    partition_property_reports,
    partition_no_action,
    partition_refusal,
    partition_valued,
)
from rhosocial.activerecord.base.derivation import (
    partition_suggestion_operations,
    partition_suggestion_outcome,
)


def _request(intent="build", **kwargs):
    return request_for(intent, PartitionStrategy.RANGE, kwargs or None)


class _ActionsDialect(DummyDialect):
    """A dialect whose maintenance answer offers a concrete expression chain."""

    def suggest_partition_maintenance(self, request):
        return partition_valued(request, (Column(self, "created_at"),))


class _NoActionDialect(DummyDialect):
    """A dialect that answers "satisfied + absent": nothing to append."""

    def suggest_partition_maintenance(self, request):
        return partition_no_action(request, "the engine already holds the layout")


def test_valued_answer_is_actionable():
    request = _request("build")
    resolution = partition_suggestion_outcome(_ActionsDialect(), request)
    assert resolution.implemented is True
    assert resolution.answer is not None
    answer = resolution.answer
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.VALUED
    assert answer.is_actionable is True
    assert len(answer.operations) == 1
    assert answer.operations_or_none() == answer.operations


def test_absent_answer_is_not_actionable():
    resolution = partition_suggestion_outcome(_NoActionDialect(), _request("build"))
    assert resolution.implemented is True
    answer = resolution.answer
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.is_actionable is False
    assert answer.operations == ()
    assert answer.alternatives == ()


def test_refusal_is_absent_with_alternatives_and_reason():
    resolution = partition_suggestion_outcome(SQLiteDialect(), _request("build"))
    answer = resolution.answer
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.is_actionable is False
    assert answer.operations == ()
    assert answer.alternatives
    assert answer.reason


def test_no_protocol_is_a_structural_skip_not_an_absent_value():
    class _NoSuggestion:
        pass

    resolution = partition_suggestion_outcome(_NoSuggestion(), _request("build"))
    assert resolution.implemented is False
    assert resolution.answer is None
    assert partition_suggestion_operations(_NoSuggestion(), _request("build")) is None


def test_refusal_keeps_its_alternatives_and_property_reports():
    report = PartitionPropertyReport("strategy", False, "HASH is unavailable")

    class _RefusingDialect(DummyDialect):
        def suggest_partition_maintenance(self, request):
            return PartitionMaintenanceSuggestion(
                operation=request.operation,
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(PartitionFallback.ADD_PARTITION, PartitionFallback.REBUILD),
                reason="no inline clause on this server",
                property_reports=(report,),
            )

    resolution = partition_suggestion_outcome(_RefusingDialect(), _request("build"))
    answer = resolution.answer
    assert answer.alternatives == (
        PartitionFallback.ADD_PARTITION,
        PartitionFallback.REBUILD,
    )
    assert answer.reason == "no inline clause on this server"
    assert answer.property_reports == (report,)


def test_valued_without_operations_is_rejected():
    with pytest.raises(ValueError, match="valued suggestion must carry"):
        PartitionMaintenanceSuggestion(
            operation=PartitionOperation.BUILD,
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
        )


def test_non_valued_with_operations_is_rejected():
    with pytest.raises(ValueError, match="must not carry operations"):
        PartitionMaintenanceSuggestion(
            operation=PartitionOperation.BUILD,
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
            operations=(object(),),
        )


def test_refused_must_be_absent_with_a_fallback_and_a_reason():
    with pytest.raises(ValueError, match="must be absent"):
        PartitionMaintenanceSuggestion(
            operation=PartitionOperation.BUILD,
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.VALUED,
            alternatives=(PartitionFallback.REBUILD,),
            reason="x",
        )
    with pytest.raises(ValueError, match="at least one alternative"):
        PartitionMaintenanceSuggestion(
            operation=PartitionOperation.BUILD,
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            reason="x",
        )
    with pytest.raises(ValueError, match="explain itself"):
        PartitionMaintenanceSuggestion(
            operation=PartitionOperation.BUILD,
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=(PartitionFallback.REBUILD,),
        )


def test_refusal_helper_supplies_a_conservative_default():
    request = request_for("add", PartitionStrategy.RANGE)
    answer = partition_refusal(request, "no mechanism")
    assert answer.alternatives == (PartitionFallback.MANUAL_MIGRATION,)
    assert answer.reports_cover(request.requested)


def test_suggestion_fields_default_to_empty():
    answer = partition_refusal(_request("build"), "no mechanism")
    assert answer.operations == ()
    assert answer.property_reports
    assert answer.reason == "no mechanism"


def test_property_reports_cover_the_request_only():
    reports = partition_property_reports(
        ("table", "keys", "cutoff", "keys"),
        ("table",),
        {"keys": "no key supplied"},
    )
    assert [report.name for report in reports] == ["table", "keys", "cutoff"]
    assert [report.honoured for report in reports] == [True, False, False]
    assert reports[0].reason == ""
    assert reports[1].reason == "no key supplied"
    assert "strategy" not in [report.name for report in reports]

    answer = partition_refusal(_request("build"), "no mechanism")
    assert answer.reports_cover((PartitionProperty.STRATEGY,)) is True
    assert not answer.reports_cover((PartitionProperty.TABLE,))
