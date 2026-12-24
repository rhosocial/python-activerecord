# tests/rhosocial/activerecord_test/feature/backend/sqlite/explain/test_sqlite_explain_index_usage_unit.py
"""Pure unit tests for the SQLite EXPLAIN index-usage classification.

No database is opened: the results are built from representative bytecode
rows and query-plan details, each shaped the way SQLite actually emits them.
These tests pin the classification outcomes and confirm that the SQLite
results return the shared ``IndexUsage`` enum members from
``rhosocial.activerecord.backend.explain`` while staying comparable with the
historical lowercase string labels.

The bytecode fixtures carry a realistic P1 (cursor number) and P4 (the b-tree's
key definition) because the classification reads those operands: P4 is a
``k(...)`` KeyInfo record for an index cursor and the table's field count
(``"4"``) for a table cursor, and P1 is what the seek/step opcodes name.
"""

import pytest

from rhosocial.activerecord.backend.explain import IndexUsage
from rhosocial.activerecord.backend.impl.sqlite.explain import (
    SQLiteExplainQueryPlanResult,
    SQLiteExplainQueryPlanRow,
    SQLiteExplainResult,
    SQLiteExplainRow,
)

#: P4 of a table cursor: the table's field count, as SQLite 3.50 writes it.
TABLE = "4"
#: P4 of an index cursor: the index's ``KeyInfo`` record.
INDEX = "k(2,,)"


def _row(addr, opcode, p1=0, p4=None, p5=0):
    return SQLiteExplainRow(addr=addr, opcode=opcode, p1=p1, p2=0, p3=0, p4=p4, p5=p5, comment=None)


def _bytecode(*specs) -> SQLiteExplainResult:
    """Build a bytecode result from ``(opcode, p1, p4, p5)`` tuples."""
    rows = [_row(addr, spec[0], *spec[1:]) for addr, spec in enumerate(specs)]
    return SQLiteExplainResult(
        raw_rows=[],
        sql="EXPLAIN SELECT ...",
        duration=0.0,
        rows=rows,
    )


def _plan(details) -> SQLiteExplainQueryPlanResult:
    """Build a query-plan result from detail texts, in plan order."""
    return SQLiteExplainQueryPlanResult(
        raw_rows=[],
        sql="EXPLAIN QUERY PLAN SELECT ...",
        duration=0.0,
        rows=[
            SQLiteExplainQueryPlanRow(id=index, parent=0, notused=0, detail=detail)
            for index, detail in enumerate(details)
        ],
    )


# result, expected member, (is_full_scan, is_index_used, is_covering_index)
BYTECODE_CASES = [
    pytest.param(
        _bytecode(("OpenRead", 0, TABLE), ("Rewind", 0), ("Next", 0)),
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan-table",
    ),
    pytest.param(
        _bytecode(("OpenRead", 1, "2"), ("Count", 1)),
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan-count-star",
    ),
    pytest.param(
        # Older SQLite output omits the key definition for table cursors.
        _bytecode(("OpenRead", 0, None), ("Rewind", 0), ("Next", 0)),
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan-table-without-p4",
    ),
    pytest.param(
        _bytecode(("OpenRead", 0, TABLE), ("SeekRowid", 0)),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="rowid-equality-is-not-an-index",
    ),
    pytest.param(
        _bytecode(("OpenRead", 0, TABLE), ("SeekGT", 0), ("Next", 0)),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="rowid-range-is-not-an-index",
    ),
    pytest.param(
        _bytecode(
            ("OpenRead", 0, TABLE),
            ("OpenRead", 1, INDEX, 2),
            ("SeekGE", 1),
            ("Next", 1),
        ),
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="index-with-lookup",
    ),
    pytest.param(
        _bytecode(
            ("OpenRead", 1, "k(3,,,)", 2),
            ("SeekGE", 1),
            ("Next", 1),
        ),
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-search",
    ),
    pytest.param(
        # A DISTINCT/ORDER BY full index scan opens the index with P5=0; the
        # old P5-based reading called this a table.
        _bytecode(("OpenRead", 2, INDEX, 0), ("Rewind", 2), ("Next", 2)),
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-index-scan",
    ),
    pytest.param(
        # UPDATE through an index, maintaining a second index it only writes.
        _bytecode(
            ("OpenWrite", 0, TABLE, 8),
            ("OpenWrite", 2, INDEX, 2),
            ("SeekGE", 2),
            ("OpenWrite", 1, "k(3,,,)", 0),
            ("IdxInsert", 1),
            ("Next", 2),
        ),
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="update-with-index-access",
    ),
    pytest.param(
        # The index is opened to record a changed row, never navigated.
        _bytecode(
            ("OpenWrite", 0, TABLE),
            ("SeekRowid", 0),
            ("OpenWrite", 1, INDEX),
            ("IdxInsert", 1),
        ),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="update-by-rowid",
    ),
    pytest.param(
        # A full scan of the table, with an index merely written along the way.
        _bytecode(
            ("OpenWrite", 0, TABLE),
            ("Rewind", 0),
            ("OpenWrite", 1, INDEX),
            ("IdxInsert", 1),
            ("Next", 0),
        ),
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="update-full-scan",
    ),
    pytest.param(
        # INSERT opens the table and its indexes for writing, and reads nothing.
        _bytecode(
            ("OpenWrite", 0, TABLE),
            ("OpenWrite", 1, INDEX),
            ("OpenWrite", 2, "k(3,,,)", 0),
            ("IdxInsert", 1),
            ("IdxInsert", 2),
        ),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="insert-has-no-read-path",
    ),
    pytest.param(
        _bytecode(
            ("OpenRead", 1, "2"),
            ("OpenRead", 0, TABLE),
            ("OpenRead", 2, INDEX, 2),
            ("Rewind", 1),
            ("SeekGE", 2),
            ("Next", 2),
            ("Next", 1),
        ),
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="join-scans-one-table-and-seeks-another",
    ),
    pytest.param(
        _bytecode(
            ("OpenRead", 1, INDEX),
            ("OpenRead", 2, "k(3,,,)", 2),
            ("SeekEQ", 1),
            ("SeekEQ", 2),
        ),
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="join-covering-indexes-only",
    ),
    pytest.param(
        _bytecode(),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="empty-bytecode",
    ),
    pytest.param(
        _bytecode(("OpenRead", 0, "not-a-key-definition")),
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="unrecognised-cursor-operand",
    ),
]

PLAN_CASES = [
    pytest.param(
        ["SEARCH order_items USING COVERING INDEX idx_items_order_sku"],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-search",
    ),
    pytest.param(
        ["SCAN orders USING COVERING INDEX idx_orders_status"],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="covering-scan",
    ),
    pytest.param(
        ["SEARCH orders USING INDEX idx_orders_status (status=?)"],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="index-with-lookup",
    ),
    pytest.param(
        ["SCAN orders USING INDEX idx_orders_status"],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="full-index-scan-with-lookups",
    ),
    pytest.param(
        ["SCAN orders"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="full-scan",
    ),
    pytest.param(
        ["SCAN orders", "USE TEMP B-TREE FOR ORDER BY"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="sort-b-tree-does-not-decide",
    ),
    pytest.param(
        ["SEARCH orders USING INTEGER PRIMARY KEY (rowid=?)"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="integer-primary-key-is-not-a-secondary-index",
    ),
    pytest.param(
        ["SEARCH tags USING PRIMARY KEY (tag=?)"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="without-rowid-primary-key",
    ),
    pytest.param(
        ["SEARCH orders USING INDEX idx_orders_status (UNINDEXED)"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="search-sqlite-marks-unindexed",
    ),
    pytest.param(
        ["SCAN docs VIRTUAL TABLE INDEX 0:M2"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="virtual-table-plan",
    ),
    pytest.param(
        ["SCAN orders", "SEARCH order_items USING COVERING INDEX idx_items_order_sku"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="join-scan-and-covering",
    ),
    pytest.param(
        [
            "SEARCH orders USING COVERING INDEX idx_orders_status (status=?)",
            "SEARCH order_items USING COVERING INDEX idx_items_order_sku",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="join-covering-and-covering",
    ),
    pytest.param(
        [
            "SEARCH orders USING INDEX idx_orders_status (status=?)",
            "SEARCH order_items USING INDEX idx_items_order_sku",
        ],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="join-lookup-and-lookup",
    ),
    pytest.param(
        [
            "MULTI-INDEX OR",
            "INDEX 1",
            "SEARCH orders USING INDEX idx_orders_status (status=?)",
            "INDEX 2",
            "SEARCH orders USING INDEX idx_orders_total (total=?)",
        ],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="multi-index-or",
    ),
    pytest.param(
        [
            "MULTI-INDEX OR",
            "INDEX 1",
            "SEARCH orders USING INTEGER PRIMARY KEY (rowid=?)",
            "INDEX 2",
            "SEARCH orders USING INDEX idx_orders_status (status=?)",
        ],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="multi-index-or-with-rowid-branch",
    ),
    pytest.param(
        [
            "MULTI-INDEX OR",
            "INDEX 1",
            "SEARCH orders USING INTEGER PRIMARY KEY (rowid=?)",
            "INDEX 2",
            "SEARCH orders USING COVERING INDEX idx_orders_status (status=?)",
        ],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="multi-index-or-mixes-rowid-and-covering",
    ),
    pytest.param(
        [
            "SCALAR SUBQUERY 1",
            "SCAN orders USING COVERING INDEX idx_orders_status",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="scalar-subquery-wrapper",
    ),
    pytest.param(
        [
            "CORRELATED SCALAR SUBQUERY 1",
            "SEARCH orders USING COVERING INDEX idx_orders_status (status=?)",
            "SCAN customers USING COVERING INDEX idx_customers_country",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="correlated-scalar-subquery-wrapper",
    ),
    pytest.param(
        [
            "CO-ROUTINE c",
            "SCAN orders USING COVERING INDEX idx_orders_status",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="co-routine-wrapper",
    ),
    pytest.param(
        [
            "MATERIALIZE q",
            "SCAN orders USING COVERING INDEX idx_orders_status",
            "SCAN q",
        ],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="materialized-cte-with-a-scan",
    ),
    pytest.param(
        [
            "COMPOUND QUERY",
            "LEFT-MOST SUBQUERY",
            "SCAN orders USING COVERING INDEX idx_orders_status",
            "UNION USING TEMP B-TREE",
            "SCAN customers USING COVERING INDEX idx_customers_country",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="compound-query-covering-branches",
    ),
    pytest.param(
        ["SEARCH orders USING AUTOMATIC COVERING INDEX (status=?)"],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="automatic-covering-index",
    ),
    pytest.param(
        ["SEARCH orders USING AUTOMATIC INDEX (status=?)"],
        IndexUsage.INDEX_WITH_LOOKUP,
        (False, True, False),
        id="automatic-index",
    ),
    pytest.param(
        ["SCAN orders", "SEARCH order_items USING AUTOMATIC COVERING INDEX (order_id=?)"],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="automatic-index-beside-a-scan",
    ),
    pytest.param(
        ['SCAN "my table"'],
        IndexUsage.FULL_SCAN,
        (True, False, False),
        id="quoted-relation-name",
    ),
    pytest.param(
        ['SEARCH "my table" USING COVERING INDEX "cover idx" (status=?)'],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="quoted-relation-and-index-names",
    ),
    pytest.param(
        [
            "BLOOM FILTER ON orders (total=?)",
            "SEARCH orders USING COVERING INDEX idx_orders_total (total=?)",
        ],
        IndexUsage.COVERING_INDEX,
        (False, True, True),
        id="bloom-filter-does-not-decide",
    ),
    pytest.param(
        ["USE TEMP B-TREE FOR ORDER BY"],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="structural-rows-only",
    ),
    pytest.param(
        [],
        IndexUsage.UNKNOWN,
        (False, False, False),
        id="empty-plan",
    ),
]


class TestBytecodeIndexUsage:
    """``SQLiteExplainResult`` returns the shared vocabulary."""

    @pytest.mark.parametrize("result, expected, flags", BYTECODE_CASES)
    def test_analyze_returns_enum_member(self, result, expected, flags):
        usage = result.analyze_index_usage()
        assert isinstance(usage, IndexUsage)
        assert usage is expected

    @pytest.mark.parametrize("result, expected, flags", BYTECODE_CASES)
    def test_properties_match_the_member(self, result, expected, flags):
        expected_full_scan, expected_index_used, expected_covering = flags

        assert result.is_full_scan is expected_full_scan
        assert result.is_index_used is expected_index_used
        assert result.is_covering_index is expected_covering

        usage = result.analyze_index_usage()
        assert result.is_full_scan is usage.is_full_scan
        assert result.is_index_used is usage.is_index_used
        assert result.is_covering_index is usage.is_covering_index


class TestQueryPlanIndexUsage:
    """``SQLiteExplainQueryPlanResult`` returns the shared vocabulary."""

    @pytest.mark.parametrize("details, expected, flags", PLAN_CASES)
    def test_analyze_returns_enum_member(self, details, expected, flags):
        usage = _plan(details).analyze_index_usage()
        assert isinstance(usage, IndexUsage)
        assert usage is expected

    @pytest.mark.parametrize("details, expected, flags", PLAN_CASES)
    def test_properties_match_the_member(self, details, expected, flags):
        result = _plan(details)
        expected_full_scan, expected_index_used, expected_covering = flags

        assert result.is_full_scan is expected_full_scan
        assert result.is_index_used is expected_index_used
        assert result.is_covering_index is expected_covering

        usage = result.analyze_index_usage()
        assert result.is_full_scan is usage.is_full_scan
        assert result.is_index_used is usage.is_index_used
        assert result.is_covering_index is usage.is_covering_index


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

    def test_sqlite_result_matches_the_historical_string(self):
        usage = _plan(["SEARCH orders USING INDEX idx_orders_status"]).analyze_index_usage()
        assert usage == "index_with_lookup"
        assert usage is IndexUsage.INDEX_WITH_LOOKUP
