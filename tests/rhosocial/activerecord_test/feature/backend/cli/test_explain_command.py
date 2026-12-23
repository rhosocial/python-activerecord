# tests/rhosocial/activerecord_test/feature/backend/cli/test_explain_command.py
"""Offline contract for the shared ``explain`` backend CLI.

The Dummy dialect formats the generic ``EXPLAIN`` grammar and refuses options
it does not advertise; a tiny fake backend records the SQL the command would
have run. That combination exercises the whole contract without a database:
input modes, explainability checks, ``--force`` and the exit codes.
"""

from __future__ import annotations

import argparse
import io
import json
import textwrap
from types import SimpleNamespace

import pytest

from rhosocial.activerecord.backend.cli import explain as explain_cli
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.schema import StatementType


class FakeDialect(DummyDialect):
    """A generic dialect that understands ``ANALYZE`` but not ``BUFFERS``."""

    def supports_explain_analyze(self) -> bool:
        return True

    def supports_explain_buffers(self) -> bool:
        return False


class FakeBackend:
    """A backend whose dialect is real and whose execution is recorded."""

    def __init__(self):
        self.dialect = FakeDialect()
        self.executed = []
        self.connected = False
        self._connection = True

    def connect(self):
        self.connected = True

    def disconnect(self):
        self.connected = False
        self._connection = None

    def execute(self, sql, params, options=None):
        self.executed.append((sql, params, options))
        return SimpleNamespace(
            data=[{"QUERY PLAN": "Seq Scan on events"}],
            duration=0.01,
            sql=sql,
        )


class FakeAdapter:
    """The smallest adapter: one fake backend, one extra connection flag."""

    def __init__(self, backend):
        self.backend = backend

    def add_connection_args(self, parser):
        parser.add_argument("--fake-connection", default=None)
        parser.add_argument("--async", action="store_true", dest="is_async")

    def open_sync_backend(self, args):
        return self.backend

    def open_async_backend(self, args):  # pragma: no cover - unused offline
        raise AssertionError("async path is not part of the offline contract")

    def run_coroutine(self, coroutine):  # pragma: no cover - unused offline
        raise AssertionError("async path is not part of the offline contract")


@pytest.fixture
def backend():
    return FakeBackend()


@pytest.fixture
def adapter(backend):
    return FakeAdapter(backend)


@pytest.fixture
def parser(adapter):
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    explain_cli.register(subparsers, adapter)
    return root


def _run(parser, adapter, argv):
    args = parser.parse_args(argv)
    out = io.StringIO()
    code = explain_cli.run(args, adapter, out=out)
    return code, out.getvalue()


def _subparser(root, name):
    for action in root._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices[name]
    raise AssertionError("no subparsers")


def test_command_is_registered(parser):
    args = parser.parse_args(["explain", "SELECT 1"])
    assert args.command == "explain"


def test_option_surface_matches_the_contract(parser):
    text = _subparser(parser, "explain").format_help()
    for option in (
        "--analyze",
        "--verbose",
        "--buffers",
        "--timing",
        "--plan-format",
        "--dry-run",
        "--force",
        "--named-query",
    ):
        assert option in text


def test_raw_sql_is_explained(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "-o", "json", "SELECT 1"])
    assert code == explain_cli.EXIT_ACTION
    assert json.loads(output) == [{"QUERY PLAN": "Seq Scan on events"}]
    assert backend.executed[0][0].startswith("EXPLAIN")
    assert backend.executed[0][2].stmt_type == StatementType.EXPLAIN
    assert backend.connected is False


def test_dry_run_prints_the_statement_and_executes_nothing(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "--dry-run", "--analyze", "SELECT 1"])
    assert code == explain_cli.EXIT_ACTION
    assert "EXPLAIN" in output
    assert "SELECT 1" in output
    assert backend.executed == []


def test_already_explain_sql_is_refused(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "EXPLAIN SELECT 1"])
    assert code == explain_cli.EXIT_USAGE
    assert backend.executed == []


def test_comment_before_explain_is_still_detected(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "-- SELECT 1\nEXPLAIN SELECT 1"])
    assert code == explain_cli.EXIT_USAGE
    assert backend.executed == []


def test_multiple_statements_are_refused(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "SELECT 1; SELECT 2"])
    assert code == explain_cli.EXIT_USAGE
    assert backend.executed == []


def test_semicolon_inside_a_literal_is_not_a_second_statement(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "SELECT 'a;b' AS v"])
    assert code == explain_cli.EXIT_ACTION
    assert len(backend.executed) == 1


def test_a_trailing_separator_is_not_a_second_statement(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "SELECT 1;"])
    assert code == explain_cli.EXIT_ACTION
    assert len(backend.executed) == 1


def test_analyze_on_dml_requires_force(parser, adapter, backend, capsys):
    code, output = _run(parser, adapter, ["explain", "--analyze", "UPDATE events SET id = 1"])
    assert code == explain_cli.EXIT_USAGE
    assert "pass --force" in capsys.readouterr().err
    assert backend.executed == []


def test_force_lets_analyze_run_on_dml(parser, adapter, backend):
    code, output = _run(
        parser,
        adapter,
        ["explain", "--analyze", "--force", "UPDATE events SET id = 1"],
    )
    assert code == explain_cli.EXIT_ACTION
    assert "ANALYZE" in backend.executed[0][0]


def test_cte_dml_requires_force(parser, adapter, backend, capsys):
    code, output = _run(
        parser,
        adapter,
        ["explain", "--analyze", "WITH x AS (SELECT 1) UPDATE events SET id = 2"],
    )
    assert code == explain_cli.EXIT_USAGE
    assert "pass --force" in capsys.readouterr().err
    assert backend.executed == []


def test_cte_dml_runs_with_force(parser, adapter, backend):
    code, output = _run(
        parser,
        adapter,
        [
            "explain",
            "--analyze",
            "--force",
            "WITH x AS (SELECT 1) UPDATE events SET id = 2",
        ],
    )
    assert code == explain_cli.EXIT_ACTION
    assert "ANALYZE" in backend.executed[0][0]


def test_cte_select_with_a_dml_word_in_a_literal_is_not_dml(parser, adapter, backend):
    code, output = _run(
        parser,
        adapter,
        ["explain", "--analyze", "WITH x AS (SELECT 'delete') SELECT * FROM x"],
    )
    assert code == explain_cli.EXIT_ACTION
    assert backend.executed != []


def test_unsupported_option_is_refused_by_the_dialect(parser, adapter, backend):
    code, output = _run(parser, adapter, ["explain", "--buffers", "SELECT 1"])
    assert code == explain_cli.EXIT_REFUSED
    assert backend.executed == []


def test_an_adapter_may_declare_async_unsupported(parser, adapter, backend, capsys):
    adapter.async_supported = False
    adapter.async_unavailable_message = "no async driver here"

    code, output = _run(parser, adapter, ["explain", "--async", "SELECT 1"])

    assert code == explain_cli.EXIT_REFUSED
    assert "no async driver here" in capsys.readouterr().err
    assert backend.executed == []


def test_an_adapter_may_supply_its_own_execution():
    """A backend whose EXPLAIN is more than one statement owns the call."""
    backend = FakeBackend()

    class HookAdapter(FakeAdapter):
        def execute_sync(self, backend, expression, options):
            return SimpleNamespace(data=[{"HOOK": "yes"}], duration=0.0, sql="HOOK")

    adapter = HookAdapter(backend)
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    explain_cli.register(subparsers, adapter)
    args = root.parse_args(["explain", "-o", "json", "SELECT 1"])
    out = io.StringIO()
    code = explain_cli.run(args, adapter, out=out)
    assert code == explain_cli.EXIT_ACTION
    assert json.loads(out.getvalue()) == [{"HOOK": "yes"}]
    assert backend.executed == []


def test_param_literals_are_typed():
    assert explain_cli._parse_params(
        ["n=5", "f=1.5", "b=true", "z=null", "items=[1,2]", "name=hello"]
    ) == {
        "n": 5,
        "f": 1.5,
        "b": True,
        "z": None,
        "items": [1, 2],
        "name": "hello",
    }


def test_named_query_conflicts_with_sql(parser, adapter, backend):
    code, output = _run(
        parser,
        adapter,
        ["explain", "--named-query", "fixture.select_query", "SELECT 1"],
    )
    assert code == explain_cli.EXIT_USAGE
    assert backend.executed == []


@pytest.fixture
def fixture_module(tmp_path, monkeypatch):
    """A module of named expressions the resolver can import."""
    path = tmp_path / "explain_fixture.py"
    path.write_text(
        textwrap.dedent(
            """
            from rhosocial.activerecord.backend.expression.objects import Table
            from rhosocial.activerecord.backend.expression.statements import (
                ExplainOptions,
                ExplainStatement,
            )
            from rhosocial.activerecord.backend.expression.statements.dql import (
                QueryStatement,
            )
            from rhosocial.activerecord.backend.expression.value_types.wildcards import (
                AllColumnsWildcard,
            )


            def select_query(dialect):
                return QueryStatement(
                    dialect,
                    select=[AllColumnsWildcard(dialect)],
                    from_=Table(dialect, "events"),
                )


            def explain_query(dialect):
                return ExplainStatement(
                    dialect, select_query(dialect), ExplainOptions()
                )


            def not_executable(dialect):
                return AllColumnsWildcard(dialect)
            """
        ),
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    return "explain_fixture"


def test_named_query_is_explained(parser, adapter, backend, fixture_module):
    code, output = _run(parser, adapter, ["explain", "--named-query", f"{fixture_module}.select_query"])
    assert code == explain_cli.EXIT_ACTION
    assert backend.executed[0][0].startswith("EXPLAIN")
    assert "events" in backend.executed[0][0]


def test_named_query_that_is_already_explain_is_refused(parser, adapter, backend, fixture_module, capsys):
    code, output = _run(parser, adapter, ["explain", "--named-query", f"{fixture_module}.explain_query"])
    assert code == explain_cli.EXIT_USAGE
    assert "already an EXPLAIN" in capsys.readouterr().err
    assert backend.executed == []


def test_named_query_that_is_not_executable_is_refused(parser, adapter, backend, fixture_module, capsys):
    code, output = _run(
        parser,
        adapter,
        ["explain", "--named-query", f"{fixture_module}.not_executable"],
    )
    assert code == explain_cli.EXIT_USAGE
    assert "not an executable statement" in capsys.readouterr().err
    assert backend.executed == []


class _FakeExecutable:
    """An expression that answers the protocol without being a real node."""

    def __init__(self, statement_type):
        self.statement_type = statement_type


def test_explainability_validation_accepts_dql_and_dml():
    assert explain_cli._validate_named_expression(_FakeExecutable(StatementType.DQL)) == StatementType.DQL
    assert explain_cli._validate_named_expression(_FakeExecutable(StatementType.DML)) == StatementType.DML


def test_explainability_validation_refuses_explain_and_ddl():
    with pytest.raises(explain_cli.ExplainUsageError):
        explain_cli._validate_named_expression(_FakeExecutable(StatementType.EXPLAIN))
    with pytest.raises(explain_cli.ExplainUsageError):
        explain_cli._validate_named_expression(_FakeExecutable(StatementType.DDL))


def test_default_plan_format_stays_bare(parser, adapter, backend):
    code, _ = _run(parser, adapter, ["explain", "SELECT 1"])

    assert code == explain_cli.EXIT_ACTION
    assert "FORMAT" not in backend.executed[0][0].upper()


def test_suggested_format_uses_the_dialect(parser, adapter, backend):
    code, _ = _run(parser, adapter, ["explain", "SELECT 1", "--suggested-format"])

    assert code == explain_cli.EXIT_ACTION
    assert "FORMAT JSON" in backend.executed[0][0].upper()


def test_explicit_plan_format_wins_over_the_dialect(parser, adapter, backend):
    code, _ = _run(parser, adapter, ["explain", "SELECT 1", "--plan-format", "text"])

    assert code == explain_cli.EXIT_ACTION
    sql = backend.executed[0][0].upper()
    assert "FORMAT JSON" not in sql
    assert "FORMAT TEXT" in sql
