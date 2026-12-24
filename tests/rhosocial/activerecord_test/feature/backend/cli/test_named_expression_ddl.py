# tests/rhosocial/activerecord_test/feature/backend/cli/test_named_expression_ddl.py
"""Offline contract for DDL named queries in the shared named-expression CLI.

Three claims, none of which needs a database:

* a DDL named query is executable and previews its SQL without a connection;
* ``--dry-run`` obtains its dialect from the adapter's ``create_dialect``
  closure and refuses, by name, when there is none -- it never connects just
  to render;
* a statement with a known ``statement_type`` executes because the operator
  named it, and ``--force`` is reserved for ``StatementType.OTHER``.
"""

import sys
import types
from argparse import Namespace
from types import SimpleNamespace

import pytest

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    CreateTableStatement,
    QueryStatement,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.named_expression.cli import (
    _execute_expression,
    handle_named_expression,
)
from rhosocial.activerecord.backend.schema import StatementType

pytestmark = [pytest.mark.feature, pytest.mark.backend]


class Provider:
    """Records what the command reported."""

    def __init__(self):
        self.rows = []
        self.title = ""

    def print_table(self, rows, title, columns):
        self.rows = rows
        self.title = title

    def display_no_result_object(self):
        pass

    def display_success(self, affected_rows, duration):
        pass

    def display_results(self, data, use_ascii):
        pass

    def display_no_data(self):
        pass

    def display_connection_error(self, error):
        pass

    def display_query_error(self, error):
        pass

    def display_unexpected_error(self, error, is_async=False):
        pass


def _args(qualified_name, **overrides):
    values = dict(
        qualified_name=qualified_name,
        example=None,
        params=[],
        describe=False,
        dry_run=False,
        list_queries=False,
        force=False,
        explain=False,
        rich_ascii=False,
        is_async=False,
    )
    values.update(overrides)
    return Namespace(**values)


def _result(affected_rows=1):
    return SimpleNamespace(data=[], affected_rows=affected_rows, duration=0.001)


def _create_table(dialect):
    """The DDL named query every test below resolves."""
    return CreateTableStatement(dialect, Table(dialect, "users"), [])


@pytest.fixture
def ddl_module(monkeypatch):
    module = types.ModuleType("ddl_cli_fixture")

    def create_users(dialect):
        """Create the users table."""
        return _create_table(dialect)

    module.create_users = create_users
    monkeypatch.setitem(sys.modules, "ddl_cli_fixture", module)
    return module


class UnclassifiedStatement:
    """An expression that reports a type nobody classified."""

    statement_type = StatementType.OTHER

    def to_sql(self):
        return "SELECT 1", ()


class TestDdlDryRun:
    def test_dry_run_renders_without_opening_a_connection(self, ddl_module, capsys):
        opened = []

        def backend_factory():
            opened.append("connection")
            return SimpleNamespace(dialect=DummyDialect())

        handle_named_expression(
            _args("ddl_cli_fixture.create_users", dry_run=True),
            Provider(),
            backend_factory=backend_factory,
            get_dialect=lambda backend: backend.dialect,
            execute_query=lambda sql, params, stmt_type: None,
            create_dialect=DummyDialect,
        )

        out = capsys.readouterr().out
        assert "[DRY RUN] SQL:" in out
        assert "CREATE TABLE" in out
        assert "Params: ()" in out
        assert opened == []

    def test_dry_run_refuses_when_no_offline_dialect_is_supplied(self, ddl_module, capsys):
        opened = []

        def backend_factory():
            opened.append("connection")
            return SimpleNamespace(dialect=DummyDialect())

        with pytest.raises(SystemExit) as exc:
            handle_named_expression(
                _args("ddl_cli_fixture.create_users", dry_run=True),
                Provider(),
                backend_factory=backend_factory,
                get_dialect=lambda backend: backend.dialect,
                execute_query=lambda sql, params, stmt_type: None,
            )

        assert exc.value.code == 1
        assert "create_dialect" in capsys.readouterr().err
        assert opened == []


class TestExecutionRule:
    def test_ddl_executes_without_force_and_reports_ddl(self, ddl_module):
        captured = []

        def execute_query(sql, params, stmt_type):
            captured.append((sql, params, stmt_type))
            return _result()

        handle_named_expression(
            _args("ddl_cli_fixture.create_users"),
            Provider(),
            backend_factory=lambda: SimpleNamespace(dialect=DummyDialect()),
            get_dialect=lambda backend: backend.dialect,
            execute_query=execute_query,
            disconnect=lambda: None,
        )

        assert len(captured) == 1
        assert captured[0][0].startswith("CREATE TABLE")
        assert captured[0][2] is StatementType.DDL

    def test_dql_still_executes_without_force(self):
        captured = []
        dialect = DummyDialect()
        from rhosocial.activerecord.backend.expression import Parameter

        expression = QueryStatement(dialect, [Parameter(dialect, 1)])
        args = Namespace(dry_run=False, force=False, explain=False, rich_ascii=False)

        _execute_expression(
            expression,
            args,
            lambda sql, params, stmt_type: captured.append(stmt_type) or _result(),
            Provider(),
        )

        assert captured == [StatementType.DQL]

    def test_unclassified_statement_is_refused_without_force(self, capsys):
        args = Namespace(dry_run=False, force=False, explain=False, rich_ascii=False)

        with pytest.raises(SystemExit) as exc:
            _execute_expression(
                UnclassifiedStatement(), args, lambda sql, params, stmt_type: None, Provider()
            )

        assert exc.value.code == 1
        assert "StatementType.OTHER" in capsys.readouterr().err

    def test_force_executes_an_unclassified_statement(self):
        captured = []
        args = Namespace(dry_run=False, force=True, explain=False, rich_ascii=False)

        _execute_expression(
            UnclassifiedStatement(),
            args,
            lambda sql, params, stmt_type: captured.append(stmt_type) or _result(),
            Provider(),
        )

        assert captured == [StatementType.OTHER]


class TestReadOnlyModes:
    def test_list_classifies_a_ddl_module_as_ddl(self, ddl_module):
        provider = Provider()

        handle_named_expression(
            _args("ddl_cli_fixture", list_queries=True),
            provider,
            backend_factory=lambda: None,
            get_dialect=lambda backend: None,
            execute_query=lambda sql, params, stmt_type: None,
            create_dialect=DummyDialect,
        )

        assert "ddl_cli_fixture" in provider.title
        assert [row["Name"] for row in provider.rows] == ["create_users"]
        assert provider.rows[0]["Tags"] == "[DDL]"

    def test_example_detail_shows_the_ddl_tag(self, ddl_module, capsys):
        handle_named_expression(
            _args("ddl_cli_fixture", example="create_users"),
            Provider(),
            backend_factory=lambda: None,
            get_dialect=lambda backend: None,
            execute_query=lambda sql, params, stmt_type: None,
            create_dialect=DummyDialect,
        )

        assert "Tags: DDL" in capsys.readouterr().out

    def test_list_lists_a_module_whose_parent_exposes_the_same_name(self, monkeypatch):
        parent = types.ModuleType("collision_pkg")
        queries = types.ModuleType("collision_pkg.queries")
        users = types.ModuleType("collision_pkg.queries.users")

        def list_users(dialect):
            """List users."""
            from rhosocial.activerecord.backend.expression import Parameter

            return QueryStatement(dialect, [Parameter(dialect, "users")])

        users.list_users = list_users
        queries.users = users  # the same name as the submodule: the collision
        parent.queries = queries
        monkeypatch.setitem(sys.modules, "collision_pkg", parent)
        monkeypatch.setitem(sys.modules, "collision_pkg.queries", queries)
        monkeypatch.setitem(sys.modules, "collision_pkg.queries.users", users)

        provider = Provider()
        handle_named_expression(
            _args("collision_pkg.queries.users", list_queries=True),
            provider,
            backend_factory=lambda: None,
            get_dialect=lambda backend: None,
            execute_query=lambda sql, params, stmt_type: None,
            create_dialect=DummyDialect,
        )

        assert "collision_pkg.queries.users" in provider.title
        assert [row["Name"] for row in provider.rows] == ["list_users"]

    def test_list_on_a_function_path_still_shows_its_detail(self, ddl_module, capsys):
        handle_named_expression(
            _args("ddl_cli_fixture.create_users", list_queries=True),
            Provider(),
            backend_factory=lambda: None,
            get_dialect=lambda backend: None,
            execute_query=lambda sql, params, stmt_type: None,
            create_dialect=DummyDialect,
        )

        out = capsys.readouterr().out
        assert "Expression: ddl_cli_fixture.create_users" in out
        assert "Tags: DDL" in out

    def test_describe_names_a_function(self, ddl_module, capsys):
        handle_named_expression(
            _args("ddl_cli_fixture.create_users", describe=True),
            Provider(),
            backend_factory=lambda: None,
            get_dialect=lambda backend: None,
            execute_query=lambda sql, params, stmt_type: None,
        )

        out = capsys.readouterr().out
        assert "Expression: ddl_cli_fixture.create_users" in out
        assert "Signature:" in out

    def test_describe_refuses_a_module(self, ddl_module, capsys):
        with pytest.raises(SystemExit) as exc:
            handle_named_expression(
                _args("ddl_cli_fixture", describe=True),
                Provider(),
                backend_factory=lambda: None,
                get_dialect=lambda backend: None,
                execute_query=lambda sql, params, stmt_type: None,
            )

        assert exc.value.code == 1
        err = capsys.readouterr().err
        assert "'ddl_cli_fixture' is a module" in err
        assert "--list" in err
