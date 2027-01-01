# tests/rhosocial/activerecord_test/feature/backend/core/test_output_presentation.py
"""Presentation-level tests for the shared rich output provider.

These cover the decisions that are made once for every backend CLI: how a
wide listing is laid out, how a partition listing is analysed (current,
future, skew, subpartitions), and how an EXPLAIN result is recognised.
"""

import io
from datetime import datetime

from rich.console import Console

from rhosocial.activerecord.backend.output_partition import build_partition_view
from rhosocial.activerecord.backend.output_rich import RichOutputProvider

NOW = datetime(2026, 12, 14, 12, 0, 0)


def _provider() -> tuple:
    stream = io.StringIO()
    console = Console(file=stream, width=120, color_system=None)
    return RichOutputProvider(console=console), stream


def _mysql_range(name, upper, rows, ordinal, subpartition=None):
    return {
        "partition_name": name,
        "subpartition_name": subpartition,
        "partition_method": "RANGE",
        "partition_expression": "year(`created_at`)",
        "partition_description": str(upper),
        "partition_ordinal_position": ordinal,
        "table_rows": rows,
        "data_length": 16384,
        "index_length": 0,
    }


class TestPartitionView:
    def test_range_marks_current_and_future(self):
        records = [
            _mysql_range("p2025", 2026, 2, 1),
            _mysql_range("p2026", 2027, 4, 2),
            _mysql_range("p2027", 2028, 0, 3),
        ]
        view = build_partition_view(records, now=NOW)

        assert view.method == "RANGE"
        assert view.scale == "year"
        assert view.current == "p2026"
        assert view.future == ["p2027"]
        assert view.missing_future is False
        assert view.total_rows == 6

    def test_range_without_future_warns(self):
        records = [
            _mysql_range("p2025", 2026, 2, 1),
            _mysql_range("p2026", 2027, 4, 2),
        ]
        view = build_partition_view(records, now=NOW)

        assert view.current == "p2026"
        assert view.future == []
        assert view.missing_future is True

    def test_maxvalue_is_not_a_prepared_future(self):
        records = [
            _mysql_range("p2026", 2027, 4, 1),
            _mysql_range("pmax", "MAXVALUE", 1, 2),
        ]
        view = build_partition_view(records, now=NOW)

        assert view.current == "p2026"
        assert view.future == []
        assert view.missing_future is True
        assert view.nodes[-1].is_max_bound is True

    def test_hash_skew_uses_every_partition(self):
        records = [
            {
                "partition_name": f"p{index}",
                "partition_method": "HASH",
                "partition_expression": "`id`",
                "table_rows": rows,
                "data_length": 16384,
            }
            for index, rows in enumerate([300, 20, 0, 0, 0, 0, 0, 0])
        ]
        view = build_partition_view(records, now=NOW)

        assert view.total_rows == 320
        assert view.skew == 7.5
        assert view.skew_partition == "p0"

    def test_subpartitions_stay_under_their_parent(self):
        records = [
            _mysql_range("p2025", 2026, 40, 1, "p2025sp0"),
            _mysql_range("p2025", 2026, 60, 1, "p2025sp1"),
            _mysql_range("p2026", 2027, 100, 2, "p2026sp0"),
            _mysql_range("p2026", 2027, 100, 2, "p2026sp1"),
        ]
        view = build_partition_view(records, now=NOW)

        assert [node.name for node in view.nodes] == ["p2025", "p2026"]
        assert [child.name for child in view.nodes[0].children] == ["p2025sp0", "p2025sp1"]
        assert view.nodes[0].display_rows == 100
        assert view.nodes[1].display_rows == 200
        assert view.current == "p2026"

    def test_open_lower_bound_compares_with_a_date_upper(self):
        """An implicit -inf lower bound must not be compared with a datetime."""
        records = [
            {"name": "p1", "upper": "2026-12-01", "partition_method": "RANGE", "row_count": 1},
            {"name": "p2", "upper": "2027-01-01", "partition_method": "RANGE", "row_count": 2},
        ]
        view = build_partition_view(records, now=NOW)

        assert view.scale == "date"
        assert view.current == "p2"

    def test_oracle_high_value_prose_yields_a_date(self):
        """Oracle's TO_DATE(...) HIGH_VALUE must still make a timeline."""
        records = [
            {
                "name": "P2026_11",
                "upper": "TO_DATE(' 2026-12-01 00:00:00', 'SYYYY-MM-DD HH24:MI:SS', 'NLS_CALENDAR=GREGORIAN')",
                "partition_method": "RANGE",
                "row_count": 2,
            },
            {
                "name": "P2026_12",
                "upper": "TO_DATE(' 2027-01-01 00:00:00', 'SYYYY-MM-DD HH24:MI:SS', 'NLS_CALENDAR=GREGORIAN')",
                "partition_method": "RANGE",
                "row_count": 3,
            },
        ]
        view = build_partition_view(records, now=NOW)

        assert view.scale == "date"
        assert view.current == "P2026_12"

    def test_open_ended_trailing_partition_is_future_but_not_prepared(self):
        """SQL Server's last partition is open-ended: future, no boundary."""
        records = [
            {"name": "p1", "upper": "2026-12-01", "partition_method": "RANGE", "row_count": 2},
            {"name": "p2", "upper": "2027-01-01", "partition_method": "RANGE", "row_count": 3},
            {"name": "p3", "upper": None, "partition_method": "RANGE", "row_count": 1},
        ]
        view = build_partition_view(records, now=NOW)

        assert view.current == "p2"
        assert view.future == ["p3"]
        assert view.missing_future is True

    def test_postgres_bound_dict_is_compact_and_dated(self):
        records = [
            {
                "name": "t_2025",
                "parent": "t",
                "strategy": "RANGE",
                "key_columns": ["created_at"],
                "bound": {
                    "lower": "2025-01-01",
                    "upper": "2026-01-01",
                    "text": "FOR VALUES FROM ('2025-01-01') TO ('2026-01-01')",
                },
                "row_count": 3,
                "size_bytes": 100,
            },
            {
                "name": "t_2026",
                "parent": "t",
                "strategy": "RANGE",
                "key_columns": ["created_at"],
                "bound": {
                    "lower": "2026-01-01",
                    "upper": "2027-01-01",
                    "text": "FOR VALUES FROM ('2026-01-01') TO ('2027-01-01')",
                },
                "row_count": 5,
                "size_bytes": 200,
            },
        ]
        view = build_partition_view(records, now=NOW)

        assert [node.name for node in view.nodes] == ["t_2025", "t_2026"]
        assert view.nodes[0].boundary == "[2025-01-01, 2026-01-01)"
        assert view.scale == "date"
        assert view.current == "t_2026"


class TestExplainRendering:
    def test_text_plan_becomes_a_tree(self):
        provider, stream = _provider()
        provider.display_results(
            [
                {"QUERY PLAN": "Seq Scan on users  (cost=0.00..35.50 rows=2550 width=4)"},
                {"QUERY PLAN": "  Filter: (id = 1)"},
            ]
        )
        output = stream.getvalue()

        assert "Seq Scan" in output
        assert "rows=2550" in output
        assert "\u2514\u2500\u2500" in output  # a tree branch

    def test_json_plan_is_not_wrapped_in_a_tree(self):
        provider, stream = _provider()
        provider.display_results([{"EXPLAIN": '{"query_block": {"select_id": 1}}'}])
        output = stream.getvalue()

        assert '"query_block"' in output
        assert "\u2514\u2500\u2500" not in output

    def test_tabular_plan_keeps_key_columns(self):
        provider, stream = _provider()
        provider.display_results(
            [
                {
                    "id": 1,
                    "select_type": "SIMPLE",
                    "table": "users",
                    "partitions": None,
                    "type": "ALL",
                    "possible_keys": None,
                    "key": None,
                    "key_len": None,
                    "ref": None,
                    "rows": 10,
                    "filtered": 100.0,
                    "Extra": "Using where",
                }
            ]
        )
        output = stream.getvalue()

        assert "select_type" in output
        assert "ALL" in output
        assert "Using where" in output

    def test_sqlite_query_plan_is_a_tree(self):
        provider, stream = _provider()
        provider.display_results(
            [
                {"id": 2, "parent": 0, "notused": 0, "detail": "SCAN users"},
            ]
        )
        output = stream.getvalue()

        assert "SCAN users" in output
        assert "\u2514\u2500\u2500" in output


class TestGenericTable:
    def test_empty_columns_are_pruned(self):
        provider, stream = _provider()
        provider.display_results(
            [
                {"name": "a", "comment": "", "indexes": [], "rows": 1},
                {"name": "b", "comment": "", "indexes": [], "rows": 2},
            ]
        )
        output = stream.getvalue()

        assert "name" in output
        assert "rows" in output
        assert "comment" not in output
        assert "indexes" not in output

    def test_wide_short_listing_is_transposed(self):
        provider, stream = _provider()
        record = {f"column_{index}": f"value {index}" for index in range(12)}
        provider.display_results([record, dict(record)])
        output = stream.getvalue()

        assert "field" in output
        assert "#1" in output
        assert "#2" in output
        assert "column_11" in output

    def test_single_record_is_printed_vertically(self):
        provider, stream = _provider()
        provider.display_results(
            [{"name": "users", "engine": "InnoDB", "rows": 10, "comment": "x"}]
        )
        output = stream.getvalue()

        assert "field" in output
        assert "value" in output


class TestPartitionRendering:
    def test_range_rendering_marks_current(self):
        provider, stream = _provider()
        provider.display_results(
            [
                _mysql_range("p2025", 2026, 2, 1),
                _mysql_range("p2026", 2027, 4, 2),
                _mysql_range("p2027", 2028, 0, 3),
                _mysql_range("p2028", 2029, 0, 4),
            ],
            kind="partitions",
            title="Partitions of demo",
        )
        output = stream.getvalue()

        assert "Partitions of demo" in output
        assert "\u25b6" in output  # current marker
        assert "\u2192" in output  # future marker
        assert "p2026" in output

    def test_hash_rendering_names_the_skew(self):
        provider, stream = _provider()
        provider.display_results(
            [
                {
                    "partition_name": f"p{index}",
                    "partition_method": "HASH",
                    "partition_expression": "`id`",
                    "table_rows": rows,
                    "data_length": 16384,
                }
                for index, rows in enumerate([300, 20, 0, 0, 0, 0, 0, 0])
            ],
            kind="partitions",
        )
        output = stream.getvalue()

        assert "skew \u00d77.50" in output
        assert "p0" in output
