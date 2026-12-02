# tests/rhosocial/activerecord_test/feature/backend/sqlite/cli/test_cli_async.py
"""``--async`` must reach the async backend, not be accepted and ignored.

``query``, ``introspect`` and ``status`` all advertise ``--async`` through the
shared connection arguments. These tests drive the shipped ``main()`` against a
real SQLite file and assert two things:

* the command produces the same kind of answer as its synchronous twin;
* the async class was actually used -- a parser that accepts a flag and a
handler that drops it would pass the first assertion while doing nothing.

Synchronous execution remains the default, so one test also pins that a run
without ``--async`` never touches the async class.
"""

import io
import json
import sqlite3
from contextlib import redirect_stderr, redirect_stdout

import pytest

from rhosocial.activerecord.backend.impl.sqlite.__main__ import main

pytest.importorskip("aiosqlite", reason="the async CLI path needs aiosqlite")

pytestmark = [pytest.mark.feature]


def run_cli(argv):
    """Run ``main()`` in-process and return ``(stdout, stderr, exit_code)``."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            main(argv)
        except SystemExit as e:
            code = e.code or 0
    return out.getvalue(), err.getvalue(), code


@pytest.fixture
def sample_db(tmp_path):
    """A file database with a table, a view, an index, a trigger and a FK."""
    db = tmp_path / "async.sqlite"
    conn = sqlite3.connect(str(db))
    conn.executescript(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT);"
        "CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id),"
        " total NUMERIC);"
        "CREATE VIEW active_users AS SELECT id, name FROM users;"
        "CREATE INDEX idx_users_email ON users(email);"
        "CREATE TRIGGER trg_users AFTER INSERT ON users BEGIN SELECT 1; END;"
        "INSERT INTO users (id, name, email) VALUES (1, 'alice', 'a@example.com'),"
        " (2, 'bob', 'b@example.com');"
        "INSERT INTO orders (id, user_id, total) VALUES (1, 1, 10), (2, 2, 20);"
    )
    conn.commit()
    conn.close()
    return str(db)


# ---------------------------------------------------------------------------
# The flag is parsed, and the default stays synchronous
# ---------------------------------------------------------------------------


def _parse(module, argv):
    import argparse

    parser = argparse.ArgumentParser(prog="x")
    subs = parser.add_subparsers(dest="command")
    module.create_parser(subs)
    return parser.parse_args(argv)


@pytest.mark.parametrize(
    "module_name,argv",
    [
        ("query", ["query", "SELECT 1"]),
        ("introspect", ["introspect", "tables"]),
        ("status", ["status", "all"]),
    ],
)
def test_async_flag_is_parsed_and_off_by_default(module_name, argv):
    import importlib

    module = importlib.import_module(
        f"rhosocial.activerecord.backend.impl.sqlite.cli.{module_name}"
    )
    assert _parse(module, argv).is_async is False
    assert _parse(module, [*argv, "--async"]).is_async is True


# ---------------------------------------------------------------------------
# query
# ---------------------------------------------------------------------------


def test_query_async_returns_data(sample_db):
    out, _, code = run_cli(
        [
            "query",
            "--db-file",
            sample_db,
            "SELECT id, name FROM users ORDER BY id",
            "-o",
            "json",
            "--async",
        ]
    )
    assert code == 0
    assert json.loads(out) == [{"id": 1, "name": "alice"}, {"id": 2, "name": "bob"}]


def test_query_sync_remains_the_default(sample_db, monkeypatch):
    from rhosocial.activerecord.backend.impl.sqlite.backend.async_backend import (
        AsyncSQLiteBackend,
    )

    seen = []

    async def spy(self, *args, **kwargs):
        seen.append(args)
        raise AssertionError("the async backend was used without --async")

    monkeypatch.setattr(AsyncSQLiteBackend, "execute", spy)
    out, _, code = run_cli(["query", "--db-file", sample_db, "SELECT 1 AS one", "-o", "json"])
    assert code == 0
    assert json.loads(out) == [{"one": 1}]
    assert seen == []


def test_query_async_executescript(tmp_path, monkeypatch):
    from rhosocial.activerecord.backend.impl.sqlite.backend.async_backend import (
        AsyncSQLiteBackend,
    )

    db = tmp_path / "script.sqlite"
    script = "CREATE TABLE t (a INTEGER, b TEXT);" "INSERT INTO t VALUES (1, 'x'), (2, 'y');"
    scripts = []
    original = AsyncSQLiteBackend.executescript

    async def spy(self, sql_script):
        scripts.append(sql_script)
        return await original(self, sql_script)

    monkeypatch.setattr(AsyncSQLiteBackend, "executescript", spy)
    out, _, code = run_cli(
        [
            "query",
            "--db-file",
            str(db),
            "--executescript",
            script,
            "-o",
            "json",
            "--async",
        ]
    )
    assert code == 0, out
    assert scripts == [script], "the async executescript path was not used"

    out, _, code = run_cli(
        ["query", "--db-file", str(db), "SELECT * FROM t ORDER BY a", "-o", "json", "--async"]
    )
    assert code == 0
    assert json.loads(out) == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def test_status_all_async(sample_db):
    out, _, code = run_cli(["status", "all", "--db-file", sample_db, "-o", "json", "--async"])
    assert code == 0
    payload = json.loads(out)
    assert payload["server_vendor"] == "SQLite"
    assert payload["configuration"]


def test_status_config_async(sample_db):
    out, _, code = run_cli(["status", "config", "--db-file", sample_db, "-o", "json", "--async"])
    assert code == 0
    items = json.loads(out)
    assert items
    assert {"name", "value", "category"} <= set(items[0])


def test_status_all_csv_falls_back_to_json_async(sample_db):
    """``all`` is nested, so a csv request still emits json."""
    out, _, code = run_cli(["status", "all", "--db-file", sample_db, "-o", "csv", "--async"])
    assert code == 0
    assert json.loads(out)["server_version"]


# ---------------------------------------------------------------------------
# introspect
# ---------------------------------------------------------------------------


def test_introspect_tables_async(sample_db):
    out, _, code = run_cli(
        ["introspect", "tables", "--db-file", sample_db, "-o", "json", "--async"]
    )
    assert code == 0
    names = [table["name"] for table in json.loads(out)]
    assert "users" in names
    assert "orders" in names


def test_introspect_columns_async(sample_db):
    out, _, code = run_cli(
        ["introspect", "columns", "users", "--db-file", sample_db, "-o", "json", "--async"]
    )
    assert code == 0
    names = [column["name"] for column in json.loads(out)]
    assert {"id", "name", "email"} <= set(names)


def test_introspect_name_rules_still_apply_async(sample_db):
    """The refusal happens before the connection, so it holds in async mode too."""
    _, err, code = run_cli(
        ["introspect", "tables", "users", "--db-file", sample_db, "-o", "json", "--async"]
    )
    assert code == 2
    assert "takes no name" in err


@pytest.mark.parametrize(
    "argv_tail",
    [
        ("tables",),
        ("views",),
        ("views", "active_users"),
        ("columns", "users"),
        ("indexes", "users"),
        ("foreign-keys", "orders"),
        ("triggers",),
        ("database",),
        ("column-profiles", "users"),
        ("value-samples", "users", "--column", "name"),
        (
            "join-coverage",
            "orders",
            "--column",
            "user_id",
            "--right-table",
            "users",
            "--right-column",
            "id",
        ),
    ],
)
def test_every_introspect_type_async(sample_db, argv_tail):
    out, _, code = run_cli(
        ["introspect", *argv_tail, "--db-file", sample_db, "-o", "json", "--async"]
    )
    assert code == 0, out
    assert out.strip()
