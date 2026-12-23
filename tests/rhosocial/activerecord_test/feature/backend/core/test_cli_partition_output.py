# tests/rhosocial/activerecord_test/feature/backend/core/test_cli_partition_output.py
"""The ``partition list`` table output uses the rich partition view.

``_print_list`` is the table-only renderer: the JSON contract is printed by
the caller before it is reached.  These tests pin the two rendering paths --
the rich view when rich is installed and the plain-text fallback when it is
not -- and the flattened record shape the maintenance listing produces.
"""

import io
from datetime import datetime

import pytest

from rhosocial.activerecord.backend.cli import partition as partition_cli

try:
    from rich.console import Console
except ImportError:  # rich is optional; without it the CLI falls back to text
    Console = None

requires_rich = pytest.mark.skipif(
    Console is None,
    reason="rich is not installed, so the partition view does not exist",
)


def _payload(year):
    """Three RANGE partitions around *year*, so one holds "now"."""
    return {
        "table": "orders",
        "scheme": "RANGE",
        "key_columns": ["created_at"],
        "partitions": [
            {
                "name": f"p{year - 1}",
                "lower": f"{year - 1}-01-01",
                "upper": f"{year}-01-01",
                "values": [],
                "row_count": 10,
                "size_bytes": 1000,
            },
            {
                "name": f"p{year}",
                "lower": f"{year}-01-01",
                "upper": f"{year + 1}-01-01",
                "values": [],
                "row_count": 60,
                "size_bytes": 6000,
            },
            {
                "name": f"p{year + 1}",
                "lower": f"{year + 1}-01-01",
                "upper": f"{year + 2}-01-01",
                "values": [],
                "row_count": 30,
                "size_bytes": 3000,
            },
        ],
    }


@requires_rich
def test_list_table_renders_the_partition_view(monkeypatch):
    stream = io.StringIO()
    console = Console(file=stream, width=120, color_system=None)
    monkeypatch.setattr(partition_cli, "_rich_console", lambda out: console)

    year = datetime.now().year
    partition_cli._print_list(_payload(year), io.StringIO())
    text = stream.getvalue()

    assert "Partitions of orders" in text
    for name in (f"p{year - 1}", f"p{year}", f"p{year + 1}"):
        assert name in text
    # Share bars and their percentages, for both rows and bytes.
    assert "\u2588" in text
    assert "%" in text
    # The partition holding now is marked current, the one after it future.
    assert "\u25b6" in text
    assert "\u2192" in text
    assert "current" in text
    assert "future" in text


def test_list_table_falls_back_to_plain_text(monkeypatch):
    monkeypatch.setattr(partition_cli, "_rich_console", lambda out: None)
    payload = _payload(datetime.now().year)
    out = io.StringIO()

    partition_cli._print_list(payload, out)
    text = out.getvalue()

    assert "table: orders" in text
    assert "scheme: RANGE" in text
    for item in payload["partitions"]:
        assert item["name"] in text
        assert item["upper"] in text
    assert "rows=" in text
    assert "size=" in text


def test_flat_bounds_render_and_clickhouse_identity_is_the_value():
    from rhosocial.activerecord.backend.output_partition import build_partition_view

    view = build_partition_view(
        [
            {
                "name": "202401",
                "lower": "202401",
                "upper": "202401",
                "values": [],
                "partition_method": "HASH",
            }
        ]
    )

    assert view.nodes[0].lower == 202401
    assert view.nodes[0].upper == 202401
    # A partition named after its value is not a range; show the value.
    assert view.nodes[0].boundary == "= 202401"
