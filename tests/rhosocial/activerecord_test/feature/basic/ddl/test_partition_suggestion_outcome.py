# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_suggestion_outcome.py
"""The three partition-suggestion states must stay distinct when consumed."""

from support.partition_requests import request_for

from rhosocial.activerecord.backend.expression import Column, PartitionByRangeClause
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionBuildSuggestion,
    PartitionFallback,
)
from rhosocial.activerecord.backend.suggestion.definitions import (
    PartitionPropertyReport,
    PartitionSuggestionOutcome,
    partition_property_reports,
)
from rhosocial.activerecord.base.derivation import partition_suggestion_outcome


def _range_strategy():
    dialect = DummyDialect()
    return PartitionByRangeClause(dialect, [Column(dialect, "created_at")])


class _ActionsDialect(DummyDialect):
    """A dialect whose build suggestion offers a concrete expression chain."""

    def suggest_partition_build(self, request):
        return PartitionBuildSuggestion(operations=(Column(self, "created_at"),))


def test_outcome_actions():
    outcome = partition_suggestion_outcome(
        _ActionsDialect(), "build", request_for("build", _range_strategy())
    )
    assert isinstance(outcome, PartitionSuggestionOutcome)
    assert outcome.state == "actions"
    assert outcome.is_actionable is True
    assert len(outcome.operations) == 1
    assert outcome.operations_or_none() == outcome.operations


def test_outcome_no_action():
    # Dummy answers None ("no action"), distinct from unsupported.
    outcome = partition_suggestion_outcome(
        DummyDialect(), "build", request_for("build", _range_strategy())
    )
    assert outcome.state == "no-action"
    assert outcome.is_actionable is False
    assert outcome.operations == ()
    assert outcome.operations_or_none() is None


def test_outcome_unsupported():
    # SQLite answers False ("explicitly unsupported") for table_alter.
    outcome = partition_suggestion_outcome(
        SQLiteDialect(), "table_alter", request_for("table_alter", _range_strategy())
    )
    assert outcome.state == "unsupported"
    assert outcome.is_actionable is False
    assert outcome.operations_or_none() is None


def test_outcome_no_protocol():
    class _NoSuggestion:
        pass

    outcome = partition_suggestion_outcome(
        _NoSuggestion(), "build", request_for("build", _range_strategy())
    )
    assert outcome.state == "no-protocol"
    assert outcome.is_actionable is False


def test_unsupported_and_no_action_are_distinct():
    """The whole point: callers must tell 'unsupported' from 'no action'."""
    unsupported = partition_suggestion_outcome(
        SQLiteDialect(), "table_alter", request_for("table_alter", _range_strategy())
    )
    no_action = partition_suggestion_outcome(
        DummyDialect(), "build", request_for("build", _range_strategy())
    )
    assert unsupported.state != no_action.state
    assert unsupported.state == "unsupported"
    assert no_action.state == "no-action"


def test_refusal_keeps_its_alternatives_and_property_reports():
    """A refusal is explainable, not silently folded into 'nothing to do'."""
    report = PartitionPropertyReport("strategy", False, "HASH is unavailable")

    class _RefusingDialect(DummyDialect):
        def suggest_partition_build(self, request):
            return PartitionBuildSuggestion(
                False,
                alternatives=(PartitionFallback.ADD_PARTITION, PartitionFallback.REBUILD),
                reason="no inline clause on this server",
                property_reports=(report,),
            )

    outcome = partition_suggestion_outcome(
        _RefusingDialect(), "build", request_for("build", _range_strategy())
    )

    assert outcome.state == "unsupported"
    assert outcome.alternatives == (PartitionFallback.ADD_PARTITION, PartitionFallback.REBUILD)
    assert outcome.reason == "no inline clause on this server"
    assert outcome.property_reports == (report,)
    assert outcome.operations_or_none() is None


def test_suggestion_fields_default_to_empty():
    suggestion = PartitionBuildSuggestion()
    assert suggestion.alternatives == ()
    assert suggestion.reason == ""
    assert suggestion.property_reports == ()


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

    outcome = PartitionSuggestionOutcome("unsupported", property_reports=reports)
    assert outcome.reports_cover(("table", "keys", "cutoff"))
    assert not outcome.reports_cover(("table", "strategy"))
