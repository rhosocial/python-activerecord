# tests/rhosocial/activerecord_test/feature/backend/sqlite/cli/test_cli_explain.py
"""SQLite end-to-end tests for the shared ``explain`` command.

The shared contract lives in the core suite; these cases prove the SQLite
adapter wires the real dialect and a real database file into it.
"""

import json

import pytest

from rhosocial.activerecord.backend.impl.sqlite.__main__ import main


def _connection_argv(tmp_path):
    return ["--db-file", str(tmp_path / "cli_explain.db")]


def test_explain_select_returns_opcodes(tmp_path, capsys):
    main(
        [
            "explain",
            "-o",
            "json",
            *_connection_argv(tmp_path),
            "SELECT 1",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list) and payload
    assert {"addr", "opcode", "p1", "p2", "p3", "p4", "p5", "comment"} <= set(payload[0])


def test_explain_dry_run_prints_the_statement(tmp_path, capsys):
    main(
        [
            "explain",
            "--dry-run",
            *_connection_argv(tmp_path),
            "SELECT 1",
        ]
    )
    text = capsys.readouterr().out
    assert text.startswith("EXPLAIN")
    assert "SELECT 1" in text


def test_explain_rejects_an_explain_statement(tmp_path, capsys):
    with pytest.raises(SystemExit) as raised:
        main(
            [
                "explain",
                *_connection_argv(tmp_path),
                "EXPLAIN SELECT 1",
            ]
        )
    assert raised.value.code == 4
    assert "already an EXPLAIN statement" in capsys.readouterr().err
