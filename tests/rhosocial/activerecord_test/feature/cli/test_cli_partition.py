# tests/rhosocial/activerecord_test/feature/cli/test_cli_partition.py
"""The ``partition`` command group: arguments, mapping, and the honest path.

The group's contract is thin on purpose: it names a request, shows the plan,
and applies it only when authorised. Everything engine-specific is the
suggestion layer's answer, so the end-to-end case here is the honest one --
SQLite, whose partition capability is UNSUPPORTED, must report and run
nothing rather than fabricate DDL.
"""

import io
import json
import sqlite3
import uuid
from contextlib import redirect_stderr, redirect_stdout

import pytest

from rhosocial.activerecord.backend.expression.bases.bases import BaseExpression
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.cli import build_parser, main
from rhosocial.activerecord.cli.commands import partition
from rhosocial.activerecord.cli.errors import CLIError

SQLITE_BACKEND = "rhosocial.activerecord.backend.impl.sqlite.backend:SQLiteBackend"
SQLITE_CONFIG = "rhosocial.activerecord.backend.impl.sqlite.config:SQLiteConnectionConfig"


def connection_args(database):
    return [
        "--backend-class",
        SQLITE_BACKEND,
        "--config-class",
        SQLITE_CONFIG,
        "--config",
        f"database={database}",
    ]


def make_model(tmp_path):
    """A module declaring one partitioned-looking model; returns its ref."""
    module_name = f"cli_partition_model_{uuid.uuid4().hex[:8]}"
    path = tmp_path / f"{module_name}.py"
    path.write_text(
        "from rhosocial.activerecord.model import ActiveRecord\n"
        "class Event(ActiveRecord):\n"
        "    __table_name__ = 'events'\n"
        "    id: int\n"
        "    created_day: str\n",
        encoding="utf-8",
    )
    return f"{module_name}:Event"


@pytest.fixture
def events_db(tmp_path):
    path = tmp_path / f"partition_{uuid.uuid4().hex[:8]}.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, created_day TEXT)")
    conn.commit()
    conn.close()
    return path


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestParser:
    def test_every_intent_parses_with_its_strategy(self):
        parser = build_parser()
        for intent in partition.INTENTS:
            args = parser.parse_args(["partition", intent, "--strategy", "RANGE", "--model", "m:C"])
            assert args.command == intent
            assert args.strategy == "RANGE"

    def test_scheme_change_is_not_an_intent(self):
        """It is answered from a model diff — the migrate group's domain."""
        assert "scheme_change" not in partition.INTENTS
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["partition", "scheme_change", "--model", "m:C"])

    def test_destructive_intents_carry_the_confirmation_flag(self):
        parser = build_parser()
        for intent in (
            "drop",
            "split",
            "merge",
            "retention",
            "table_alter",
            "table_drop",
        ):
            args = parser.parse_args(
                ["partition", intent, "--strategy", "RANGE", "--model", "m:C", "--yes"]
            )
            assert args.yes is True

    def test_build_carries_the_declaration_words(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "partition",
                "build",
                "--strategy",
                "RANGE",
                "--model",
                "m:C",
                "--key",
                "created_day",
                "--key",
                "tenant",
                "--definition",
                "PARTITION p0 VALUES LESS THAN (10)",
                "--count",
                "4",
                "--subpartition-by",
                "HASH",
                "--subpartition-count",
                "2",
                "--interval",
                "NUMTODSINTERVAL(1, 'DAY')",
                "--cluster-key",
                "tenant",
                "--source",
                "fk_events_tenant",
            ]
        )
        assert args.key == ["created_day", "tenant"]
        assert args.count == 4
        assert args.subpartition_by == "HASH"
        assert args.cluster_key == ["tenant"]


class TestRequestMapping:
    def _args(self, command="build", **overrides):
        parser = build_parser()
        argv = ["partition", command, "--strategy", "RANGE", "--model", "m:C"]
        for key, values in overrides.items():
            flag = "--" + key.replace("_", "-")
            for value in values if isinstance(values, list) else [values]:
                argv.extend([flag, value])
        return parser.parse_args(argv)

    def test_build_maps_keys_definitions_and_subpartition(self):
        from rhosocial.activerecord.backend.suggestion import PartitionStrategy

        request = partition.build_request(
            self._args(
                key=["created_day"],
                definition=["p0"],
                subpartition_by="HASH",
                subpartition_count="2",
            )
        )
        assert request.strategy is PartitionStrategy.RANGE
        assert request.keys == ("created_day",)
        assert request.definitions == ("p0",)
        assert request.subpartition.strategy is PartitionStrategy.HASH
        assert request.subpartition.count == 2

    def test_retention_maps_the_cutoff(self):
        request = partition.build_request(self._args(command="retention", cutoff="2026-01-01"))
        assert request.cutoff == "2026-01-01"

    def test_table_alter_maps_mode_and_count(self):
        request = partition.build_request(
            self._args(command="table_alter", mode="coalesce", count="4")
        )
        assert request.mode.value == "coalesce"
        assert request.count == 4

    def test_an_unknown_strategy_word_is_a_usage_error(self):
        with pytest.raises(CLIError):
            partition.build_request(self._args(command="drop", strategy=["NOPE"]))


class TestDryRunDestructive:
    """A destructive verb under --dry-run renders the plan and refuses nothing."""

    class _DropStatement(BaseExpression):
        def __init__(self, table):
            super().__init__(DummyDialect())
            self.table = table

        def to_sql(self):
            return f"DROP TABLE {self.table}", ()

    class _DropDialect:
        def supports_table_partitioning(self):
            return True

        def supports_automatic_partitioning(self):
            return False

        def suggest_partition_table_drop(self, request):
            from rhosocial.activerecord.backend.suggestion import (
                PartitionTableDropSuggestion,
            )

            return PartitionTableDropSuggestion(
                operations=(TestDryRunDestructive._DropStatement(request.table),)
            )

    class _DropBackend:
        def __init__(self):
            self.dialect = TestDryRunDestructive._DropDialect()
            self.executed = []

        def execute(self, sql, params=None, options=None):
            self.executed.append(sql)

        def change_chain_refusals(self, statements, *, authorized_destructive=False):
            if authorized_destructive:
                return []
            return ["refused destructive DDL (DropTableStatement)"]

    class _Model:
        model_fields = {"id": object()}
        __table_name__ = "events"

        def backend(self):
            return TestDryRunDestructive._DropBackend()

    def _ctx(self, argv):
        from rhosocial.activerecord.cli.runtime import RuntimeContext

        args = build_parser().parse_args(argv)
        return RuntimeContext(args, self._Model(), False)

    def test_dry_run_renders_the_destructive_plan(self, capsys):
        ctx = self._ctx(
            ["partition", "table_drop", "--strategy", "RANGE", "--model", "m:C", "--dry-run"]
        )
        code = partition.SYNC_HANDLERS["partition"](ctx)
        out = capsys.readouterr().out
        assert code == 0
        assert "DROP TABLE events" in out
        assert "no changes written" in out

    def test_dry_run_addresses_the_models_own_table_by_default(self, capsys):
        # ``--table`` is left unset: the request must still name a table,
        # and the model's own is the documented default.
        ctx = self._ctx(
            ["partition", "table_drop", "--strategy", "RANGE", "--model", "m:C", "--dry-run"]
        )
        code = partition.SYNC_HANDLERS["partition"](ctx)
        out = capsys.readouterr().out
        assert code == 0
        assert "DROP TABLE events" in out
        assert "no changes written" in out

    def test_live_destructive_run_without_yes_is_refused(self):
        from rhosocial.activerecord.cli.errors import ConfirmationRequiredError

        ctx = self._ctx(["partition", "table_drop", "--strategy", "RANGE", "--model", "m:C"])
        with pytest.raises(ConfirmationRequiredError):
            partition.SYNC_HANDLERS["partition"](ctx)

    def test_live_authorised_run_reports_what_it_applied(self, capsys):
        backend = TestDryRunDestructive._DropBackend()

        class _OneModel(TestDryRunDestructive._Model):
            def backend(self):
                return backend

        args = build_parser().parse_args(
            ["partition", "table_drop", "--strategy", "RANGE", "--model", "m:C", "--yes"]
        )
        from rhosocial.activerecord.cli.runtime import RuntimeContext

        ctx = RuntimeContext(args, _OneModel(), False)
        code = partition.SYNC_HANDLERS["partition"](ctx)
        out = capsys.readouterr().out
        assert code == 0
        assert "1 statement(s) applied" in out
        assert backend.executed == ["DROP TABLE events"]

    def test_dry_run_json_claims_nothing_was_applied(self, capsys):
        ctx = self._ctx(
            [
                "partition",
                "table_drop",
                "--strategy",
                "RANGE",
                "--model",
                "m:C",
                "--dry-run",
                "-o",
                "json",
            ]
        )
        code = partition.SYNC_HANDLERS["partition"](ctx)
        out = capsys.readouterr().out
        payload = json.loads(out)
        assert code == 0
        assert payload["applied"] == 0
        assert [stmt["sql"] for stmt in payload["statements"]] == ["DROP TABLE events"]


class TestEndToEnd:
    def test_unsupported_capability_reports_and_runs_nothing(self, tmp_path, events_db):
        model_ref = make_model(tmp_path)
        code, out, err = run(
            [
                "partition",
                "build",
                "--strategy",
                "RANGE",
                "--model",
                model_ref,
                "--key",
                "created_day",
                "--path",
                str(tmp_path),
                *connection_args(events_db),
            ]
        )
        assert code == 0
        assert "not-supported" in out
        conn = sqlite3.connect(events_db)
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        conn.close()
        assert "events" in tables  # the pre-created table, untouched

    def test_json_output_names_the_outcome(self, tmp_path, events_db):
        model_ref = make_model(tmp_path)
        code, out, err = run(
            [
                "partition",
                "table_drop",
                "--strategy",
                "RANGE",
                "--model",
                model_ref,
                "-o",
                "json",
                "--path",
                str(tmp_path),
                *connection_args(events_db),
            ]
        )
        assert code == 0
        payload = json.loads(out)
        assert payload["command"] == "partition"
        assert payload["intent"] == "table_drop"
        assert payload["capability"] == "unsupported"
        assert payload["applied"] == 0
