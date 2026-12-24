# tests/rhosocial/activerecord_test/feature/backend/sqlite/explain/test_sqlite_explain_index_usage_unit.py
"""Pure unit tests for the SQLite EXPLAIN index-usage classification.

No database is opened: the results are built from representative bytecode
rows and query-plan details.  These tests pin the classification outcomes and
confirm that the SQLite results return the shared ``IndexUsage`` enum members
from ``rhosocial.activerecord.backend.explain`` while staying comparable
with the historical lowercase string labels.
"""

import pytest

from rhosocial.activerecord.backend.explain import IndexUsage
from rhosocial.activerecord.backend.impl.sqlite.explain import (
    SQLiteExplainQueryPlanResult,
    SQLiteExplainQueryPlanRow,
    SQLiteExplainResult,
    SQLiteExplainRow,
)


@pytest.fixture()
def bytecode_rows():
    def make(opcodes):
        return [
            SQLiteExplainRow(
                addr=addr,
                opcode=opcode,
                p1=0,
                p2=0,
                p3=0,
                p4=None,
                p5=0,
                comment=None,
            )
            for addr, opcode in enumerate(opcodes)
        ]

    return make


@pytest.fixture()
def bytecode_result(bytecode_rows):
    def make(opcodes):
        return SQLiteExplainResult(
            raw_rows=[],
            sql="EXPLAIN SELECT ...",
            duration=0.0,
            rows=bytecode_rows(opcodes),
        )

    return make


@pytest.fixture()
def plan_result():
    def make(details):
        return SQLiteExplainQueryPlanResult(
            raw_rows=[],
            sql="EXPLAIN QUERY PLAN SELECT ...",
            duration=0.0,
            rows=[
                SQLiteExplainQueryPlanRow(id=row_id, parent=0, notused=0, detail=detail)
                for row_id, detail in enumerate(details)
            ],
        )

    return make


# opcodes, expected member, (is_full_scan, is_index_used, is_covering_index)
BYTECODE_CASES = [
    pytest.param(
        ["OpenRead", "Rewind", "Next"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan",
    ),
    pytest.param(
        ["OpenRead", "OpenRead", "SeekGE"],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="index-with-lookup",
    ),
    pytest.param(
        ["OpenRead", "SeekGE"],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-index",
    ),
    pytest.param(
        ["SeekGE"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="unknown",
    ),
]

PLAN_CASES = [
    pytest.param(
        ["SEARCH order_items USING COVERING INDEX idx_items_order_sku"],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-index",
    ),
    pytest.param(
        ["SEARCH orders USING INDEX idx_orders_status (status=?)"],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="index-with-lookup",
    ),
    pytest.param(
        ["SCAN orders"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan",
    ),
    pytest.param(
        ["USE TEMP B-TREE FOR ORDER BY"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="unknown",
    ),
]


class TestBytecodeIndexUsage:
    """``SQLiteExplainResult`` returns the shared vocabulary."""

    @pytest.mark.parametrize("opcodes, expected, flags", BYTECODE_CASES)
    def test_analyze_returns_enum_member(self, bytecode_result, opcodes, expected, flags):
        usage = bytecode_result(opcodes).analyze_index_usage()
        assert isinstance(usage, IndexUsage)
        assert usage is expected

    @pytest.mark.parametrize("opcodes, expected, flags", BYTECODE_CASES)
    def test_properties_match_the_member(self, bytecode_result, opcodes, expected, flags):
        result = bytecode_result(opcodes)
        expected_full_scan, expected_index_used, expected_covering = flags

        assert result.is_full_scan is expected_full_scan
        assert result.is_index_used is expected_index_used
        assert result.is_covering_index is expected_covering

        usage = result.analyze_index_usage()
        assert result.is_full_scan is usage.is_full_scan
        assert result.is_index_used is usage.is_index_used
        assert result.is_covering_index is usage.is_covering_index

    def test_empty_bytecode_is_still_reported_as_full_scan(self, bytecode_result):
        # Legacy behaviour: no seek opcode means "no index used", even when
        # the bytecode contains no rows at all.
        result = bytecode_result([])
        assert result.analyze_index_usage() is IndexUsage.FULL_SCAN
        assert result.is_full_scan is True
        assert result.is_index_used is False
        assert result.is_covering_index is False


class TestQueryPlanIndexUsage:
    """``SQLiteExplainQueryPlanResult`` returns the shared vocabulary."""

    @pytest.mark.parametrize("details, expected, flags", PLAN_CASES)
    def test_analyze_returns_enum_member(self, plan_result, details, expected, flags):
        usage = plan_result(details).analyze_index_usage()
        assert isinstance(usage, IndexUsage)
        assert usage is expected

    @pytest.mark.parametrize("details, expected, flags", PLAN_CASES)
    def test_properties_match_the_member(self, plan_result, details, expected, flags):
        result = plan_result(details)
        expected_full_scan, expected_index_used, expected_covering = flags

        assert result.is_full_scan is expected_full_scan
        assert result.is_index_used is expected_index_used
        assert result.is_covering_index is expected_covering

        usage = result.analyze_index_usage()
        assert result.is_full_scan is usage.is_full_scan
        assert result.is_index_used is usage.is_index_used
        assert result.is_covering_index is usage.is_covering_index

    def test_empty_query_plan_is_still_reported_as_unknown(self, plan_result):
        # Legacy behaviour: an empty plan matches no keyword, so it stays
        # explicitly unknown rather than being guessed.
        result = plan_result([])
        assert result.analyze_index_usage() is IndexUsage.UNKNOWN
        assert result.is_full_scan is False
        assert result.is_index_used is False
        assert result.is_covering_index is False


class TestLegacyStringCompatibility:
    """The enum still compares and stringifies like the historical labels."""

    def test_enum_equals_the_historical_string(self):
        assert IndexUsage.COVERING_INDEX == "covering_index"
        assert IndexUsage.FULL_SCAN == "full_scan"
        assert IndexUsage.INDEX_WITH_LOOKUP == "index_with_lookup"
        assert IndexUsage.UNKNOWN == "unknown"

    def test_enum_stringifies_to_the_lowercase_word(self):
        assert str(IndexUsage.COVERING_INDEX) == "covering_index"
        assert str(IndexUsage.INDEX_WITH_LOOKUP) == "index_with_lookup"

    def test_sqlite_result_matches_the_historical_string(self, plan_result):
        usage = plan_result(["SEARCH orders USING INDEX idx_orders_status"]).analyze_index_usage()
        assert usage == "index_with_lookup"
        assert usage is IndexUsage.INDEX_WITH_LOOKUP
