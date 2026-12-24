# tests/rhosocial/activerecord_test/feature/backend/core/test_index_coverage_analysis.py
"""Static index-coverage analysis: pure metadata in, pure verdict out."""

from typing import Optional

import pytest

from rhosocial.activerecord.backend.analysis import (
    CoveringIndexAdvice,
    IndexCoverageAnalyzer,
    IndexCoverageReport,
    IndexCoverageRequest,
    IndexCoverageRules,
    IndexCoverageVerdict,
    QueryColumnFact,
    QueryColumnRole,
)
from rhosocial.activerecord.backend.introspection.types import (
    IndexColumnInfo,
    IndexInfo,
)


def _column(
    name: str,
    *,
    ordinal: int = 0,
    included: bool = False,
    prefix: Optional[int] = None,
    expression: Optional[str] = None,
) -> IndexColumnInfo:
    return IndexColumnInfo(
        name=name,
        ordinal_position=ordinal,
        is_included=included,
        prefix_length=prefix,
        expression=expression,
    )


def _index(
    name: str,
    *columns: IndexColumnInfo,
    visible: bool = True,
    filter_condition: Optional[str] = None,
) -> IndexInfo:
    return IndexInfo(
        name=name,
        table_name="items",
        columns=list(columns),
        is_visible=visible,
        filter_condition=filter_condition,
    )


def _request(
    facts,
    indexes,
    primary_key=(),
) -> IndexCoverageRequest:
    return IndexCoverageRequest(
        table_name="items",
        primary_key=tuple(primary_key),
        query_columns=tuple(facts),
        indexes=tuple(indexes),
    )


def _analyze(facts, indexes, rules=None, primary_key=()):
    analyzer = IndexCoverageAnalyzer(rules or IndexCoverageRules())
    request = _request(facts, indexes, primary_key=primary_key)
    return analyzer, request, analyzer.analyze(request)


class TestAnalysisVocabulary:
    def test_roles_print_their_literal(self):
        assert str(QueryColumnRole.PREDICATE) == "predicate"
        assert QueryColumnRole("output") is QueryColumnRole.OUTPUT

    def test_a_fact_coerces_a_string_role(self):
        fact = QueryColumnFact("status", role="predicate")
        assert fact.role is QueryColumnRole.PREDICATE

    def test_a_fact_refuses_an_unknown_role(self):
        with pytest.raises(ValueError):
            QueryColumnFact("status", role="filter")

    def test_a_request_refuses_foreign_objects(self):
        with pytest.raises(ValueError):
            _request([("status", QueryColumnRole.OUTPUT)], [])
        with pytest.raises(ValueError):
            _request([], [object()])


class TestCoveringVerdict:
    def test_key_columns_cover_every_role(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"), _column("status"))],
        )
        assert report.verdict is IndexCoverageVerdict.COVERING
        assert report.covered_columns == ("tenant", "status")
        assert report.uncovered_columns == ()
        assert report.reason == ""

    def test_order_and_group_are_covered_by_keys(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("created", QueryColumnRole.ORDER),
                QueryColumnFact("status", QueryColumnRole.GROUP),
            ],
            [_index("idx", _column("created"), _column("status"))],
        )
        assert report.verdict is IndexCoverageVerdict.COVERING

    def test_a_missing_output_column_needs_a_lookup(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert report.covered_columns == ("tenant",)
        assert report.uncovered_columns == ("status",)
        assert "status" in report.reason

    def test_the_reports_follow_the_request_order(self):
        _, _, reports = _analyze(
            [QueryColumnFact("a", QueryColumnRole.PREDICATE)],
            [_index("zzz", _column("a")), _index("aaa", _column("b"))],
        )
        assert [report.index_name for report in reports] == ["zzz", "aaa"]


class TestImplicitPrimaryKeySuffix:
    def test_the_suffix_covers_when_the_rule_is_on(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("id", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
            rules=IndexCoverageRules(appends_primary_key=True),
            primary_key=("id",),
        )
        assert report.verdict is IndexCoverageVerdict.COVERING
        assert report.covered_columns == ("tenant", "id")

    def test_the_suffix_is_absent_when_the_rule_is_off(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("id", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
            primary_key=("id",),
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert report.uncovered_columns == ("id",)

    def test_an_explicit_key_column_is_not_appended_twice(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("id", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("id"))],
            rules=IndexCoverageRules(appends_primary_key=True),
            primary_key=("id",),
        )
        assert report.verdict is IndexCoverageVerdict.COVERING
        assert report.covered_columns == ("id",)

    def test_a_composite_primary_key_is_appended_in_request_order(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("a", QueryColumnRole.OUTPUT),
                QueryColumnFact("b", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
            rules=IndexCoverageRules(appends_primary_key=True),
            primary_key=("a", "b"),
        )
        assert report.verdict is IndexCoverageVerdict.COVERING


class TestIncludedColumns:
    def test_include_covers_an_output_only_fact(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"), _column("status", included=True))],
        )
        assert report.verdict is IndexCoverageVerdict.COVERING

    def test_include_does_not_cover_a_predicate(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
                QueryColumnFact("status", QueryColumnRole.PREDICATE),
            ],
            [_index("idx", _column("tenant"), _column("status", included=True))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert report.covered_columns == ("tenant",)
        assert report.uncovered_columns == ("status",)

    def test_include_does_not_cover_a_group(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.GROUP)],
            [_index("idx", _column("status", included=True))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP

    def test_the_rule_can_refuse_include_coverage(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status", included=True))],
            rules=IndexCoverageRules(include_columns_cover=False),
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP

    def test_a_key_column_covers_an_output_fact_without_include(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status"))],
        )
        assert report.verdict is IndexCoverageVerdict.COVERING

    def test_an_expression_include_entry_is_not_a_plain_column(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status", included=True, expression="lower(status)"))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP


class TestConservativeBlockers:
    def test_an_expression_key_is_unknown(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("lower_email", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("lower_email", expression="lower(email)"))],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN
        assert report.covered_columns == ()
        assert report.uncovered_columns == ()
        assert "expression" in report.reason

    def test_a_prefix_key_is_unknown_not_lookup(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("name", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("name", prefix=10))],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN
        assert report.covered_columns == ()
        assert report.uncovered_columns == ()
        assert "prefix" in report.reason

    def test_the_prefix_rule_can_be_declared_safe(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("name", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("name", prefix=10))],
            rules=IndexCoverageRules(prefix_breaks_coverage=False),
        )
        assert report.verdict is IndexCoverageVerdict.COVERING

    def test_a_partial_index_is_unknown(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("status", QueryColumnRole.PREDICATE),
                QueryColumnFact("id", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("status"), _column("id"), filter_condition="status = 'active'")],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN
        assert "partial" in report.reason

    def test_the_partial_rule_can_be_declared_sufficient(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("status"), filter_condition="status = 'active'")],
            rules=IndexCoverageRules(partial_index_needs_implication=False),
        )
        assert report.verdict is IndexCoverageVerdict.COVERING

    def test_unknown_wins_over_a_lookup(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("id", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("name", prefix=5))],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN

    def test_every_triggered_blocker_is_named_in_order(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("lower_email", QueryColumnRole.OUTPUT)],
            [
                _index(
                    "idx",
                    _column("lower_email", expression="lower(email)"),
                    _column("name", prefix=4),
                    filter_condition="active = 1",
                )
            ],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN
        expression_at = report.reason.index("expression")
        prefix_at = report.reason.index("prefix")
        partial_at = report.reason.index("partial")
        assert expression_at < prefix_at < partial_at


class TestVisibility:
    def test_a_hidden_index_keeps_a_covering_verdict_but_says_so(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status"), visible=False)],
        )
        assert report.verdict is IndexCoverageVerdict.COVERING
        assert "invisible" in report.reason

    def test_a_hidden_index_keeps_a_lookup_verdict_and_says_so(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("id", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status"), visible=False)],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert report.uncovered_columns == ("id",)
        assert "columns not supplied" in report.reason
        assert "invisible" in report.reason

    def test_a_hidden_index_keeps_an_unknown_verdict_and_says_so(self):
        _, _, (report,) = _analyze(
            [QueryColumnFact("lower_email", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("lower_email", expression="lower(email)"), visible=False)],
        )
        assert report.verdict is IndexCoverageVerdict.UNKNOWN
        assert "expression" in report.reason
        assert "invisible" in report.reason


class TestOrderingAndDeduplication:
    def test_declared_ordinals_decide_key_order(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("a", QueryColumnRole.OUTPUT),
                QueryColumnFact("b", QueryColumnRole.OUTPUT),
                QueryColumnFact("z", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("b", ordinal=2), _column("a", ordinal=1))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert analyzer.advise(request, report).key_columns == ("a", "b")

    def test_list_order_survives_when_an_ordinal_is_missing(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("a", QueryColumnRole.OUTPUT),
                QueryColumnFact("z", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("b", ordinal=2), _column("a"))],
        )
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert analyzer.advise(request, report).key_columns == ("b", "a")

    def test_a_column_appearing_in_several_facts_is_listed_once(self):
        _, _, (report,) = _analyze(
            [
                QueryColumnFact("b", QueryColumnRole.OUTPUT),
                QueryColumnFact("a", QueryColumnRole.PREDICATE),
                QueryColumnFact("b", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("a"))],
        )
        assert report.covered_columns == ("a",)
        assert report.uncovered_columns == ("b",)


class TestEmptyQuery:
    def test_no_query_columns_yields_unknown_for_every_index(self):
        _, _, reports = _analyze(
            [],
            [_index("one", _column("a")), _index("two", _column("b"))],
        )
        assert [report.verdict for report in reports] == [
            IndexCoverageVerdict.UNKNOWN,
            IndexCoverageVerdict.UNKNOWN,
        ]
        for report in reports:
            assert report.covered_columns == ()
            assert report.uncovered_columns == ()
            assert "nothing to prove" in report.reason

    def test_an_empty_index_list_yields_no_reports(self):
        _, _, reports = _analyze([QueryColumnFact("a")], [])
        assert reports == ()


class TestAdvice:
    def test_a_lookup_report_gets_the_missing_key_columns(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
        )
        advice = analyzer.advise(request, report)
        assert isinstance(advice, CoveringIndexAdvice)
        assert advice.base_index == "idx"
        assert advice.key_columns == ("tenant",)
        assert advice.append_columns == ("status",)
        assert advice.use_include is False

    def test_the_implicit_suffix_is_not_restated_in_the_advice(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("id", QueryColumnRole.OUTPUT),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"))],
            rules=IndexCoverageRules(appends_primary_key=True),
            primary_key=("id",),
        )
        advice = analyzer.advise(request, report)
        assert report.verdict is IndexCoverageVerdict.NEEDS_LOOKUP
        assert report.covered_columns == ("tenant", "id")
        assert advice.key_columns == ("tenant",)
        assert advice.append_columns == ("status",)
        assert "id" not in advice.key_columns

    def test_a_covering_report_gets_no_advice(self):
        analyzer, request, (report,) = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("status"))],
        )
        assert analyzer.advise(request, report) is None

    def test_an_unknown_report_gets_no_advice(self):
        analyzer, request, (report,) = _analyze(
            [QueryColumnFact("name", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("name", prefix=10))],
        )
        assert analyzer.advise(request, report) is None

    def test_a_report_from_another_request_raises(self):
        analyzer, request, _ = _analyze(
            [QueryColumnFact("status", QueryColumnRole.OUTPUT)],
            [_index("idx", _column("tenant"))],
        )
        foreign = IndexCoverageReport(
            index_name="other",
            verdict=IndexCoverageVerdict.NEEDS_LOOKUP,
            uncovered_columns=("status",),
        )
        with pytest.raises(ValueError):
            analyzer.advise(request, foreign)

    def test_missing_columns_already_in_the_key_yield_no_advice(self):
        analyzer, request, _ = _analyze(
            [QueryColumnFact("tenant", QueryColumnRole.PREDICATE)],
            [_index("idx", _column("tenant"))],
        )
        report = IndexCoverageReport(
            index_name="idx",
            verdict=IndexCoverageVerdict.NEEDS_LOOKUP,
            uncovered_columns=("tenant",),
        )
        assert analyzer.advise(request, report) is None

    def test_duplicate_key_metadata_is_condensed(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant", ordinal=1), _column("tenant", ordinal=2))],
        )
        advice = analyzer.advise(request, report)
        assert advice.key_columns == ("tenant",)

    def test_a_hidden_index_still_gets_advice(self):
        analyzer, request, (report,) = _analyze(
            [
                QueryColumnFact("tenant", QueryColumnRole.PREDICATE),
                QueryColumnFact("status", QueryColumnRole.OUTPUT),
            ],
            [_index("idx", _column("tenant"), visible=False)],
        )
        advice = analyzer.advise(request, report)
        assert advice.append_columns == ("status",)
        assert "invisible" in report.reason
