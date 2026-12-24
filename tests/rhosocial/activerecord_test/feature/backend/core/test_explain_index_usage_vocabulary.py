# tests/rhosocial/activerecord_test/feature/backend/core/test_explain_index_usage_vocabulary.py
"""The shared EXPLAIN index-usage vocabulary.

The plan-level verdict is one closed set for every engine.  Members keep the
historical string values, so a consumer that compared against ``"covering_index"``
before the enum existed still compares equal.
"""

from rhosocial.activerecord.backend.explain import ExplainIndexUsage, IndexUsage


class _Plan:
    """A minimal EXPLAIN result that answers the protocol."""

    def __init__(self, usage: IndexUsage) -> None:
        self.usage = usage

    def analyze_index_usage(self) -> IndexUsage:
        return self.usage


class TestIndexUsageValues:
    def test_members_keep_the_historical_literals(self):
        assert IndexUsage.FULL_SCAN == "full_scan"
        assert IndexUsage.INDEX_WITH_LOOKUP == "index_with_lookup"
        assert IndexUsage.COVERING_INDEX == "covering_index"
        assert IndexUsage.UNKNOWN == "unknown"

    def test_the_literal_also_looks_up_a_member(self):
        assert IndexUsage("covering_index") is IndexUsage.COVERING_INDEX

    def test_str_prints_the_literal(self):
        assert str(IndexUsage.INDEX_WITH_LOOKUP) == "index_with_lookup"
        assert f"{IndexUsage.FULL_SCAN}" == "full_scan"

    def test_value_attribute_is_the_literal(self):
        assert IndexUsage.UNKNOWN.value == "unknown"

    def test_string_concatenation_still_works(self):
        assert "plan:" + IndexUsage.COVERING_INDEX == "plan:covering_index"


class TestIndexUsageProperties:
    def test_full_scan(self):
        assert IndexUsage.FULL_SCAN.is_full_scan is True
        assert IndexUsage.FULL_SCAN.is_index_used is False
        assert IndexUsage.FULL_SCAN.is_covering_index is False

    def test_index_with_lookup(self):
        assert IndexUsage.INDEX_WITH_LOOKUP.is_full_scan is False
        assert IndexUsage.INDEX_WITH_LOOKUP.is_index_used is True
        assert IndexUsage.INDEX_WITH_LOOKUP.is_covering_index is False

    def test_covering_index(self):
        assert IndexUsage.COVERING_INDEX.is_full_scan is False
        assert IndexUsage.COVERING_INDEX.is_index_used is True
        assert IndexUsage.COVERING_INDEX.is_covering_index is True

    def test_unknown(self):
        assert IndexUsage.UNKNOWN.is_full_scan is False
        assert IndexUsage.UNKNOWN.is_index_used is False
        assert IndexUsage.UNKNOWN.is_covering_index is False


class TestExplainIndexUsageProtocol:
    def test_a_result_with_the_method_satisfies_the_protocol(self):
        assert isinstance(_Plan(IndexUsage.COVERING_INDEX), ExplainIndexUsage)

    def test_the_protocol_returns_what_it_was_given(self):
        plan = _Plan(IndexUsage.INDEX_WITH_LOOKUP)
        assert plan.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_an_object_without_the_method_does_not_satisfy_it(self):
        assert not isinstance(object(), ExplainIndexUsage)
