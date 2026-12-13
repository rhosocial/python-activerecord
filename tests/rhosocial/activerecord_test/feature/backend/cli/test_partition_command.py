# tests/rhosocial/activerecord_test/feature/cli/test_partition_command.py
"""Offline contract for the shared ``partition`` backend CLI.

The Dummy backend is the subject: its dialect declares no partition
maintenance, so every operation is structurally absent or an explicit
refusal. That is exactly what the shared command must render honestly, and it
needs no database.
"""

from __future__ import annotations

import argparse
import io
import json

import pytest

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.impl.dummy.backend import DummyBackend
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionOperation,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.cli import partition as partition_cli


class FakeAdapter:
    """The smallest adapter: a Dummy backend and a Table from ``--table``."""

    def add_connection_args(self, parser):
        parser.add_argument("--fake-connection", default=None)

    def open_backend(self, args):
        return DummyBackend()

    def resolve_table(self, backend, args):
        return Table(backend.dialect, args.table, schema_name=args.schema)

    def make_definition(self, dialect, text):
        name, _, value = text.partition("=")
        return PartitionDefinitionExpression(dialect, name=name, less_than=[value])

    def make_subpartition(self, dialect, text):
        return None


@pytest.fixture
def adapter():
    return FakeAdapter()


@pytest.fixture
def parser(adapter):
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    partition_cli.register(subparsers, adapter)
    return root


def _run(parser, adapter, argv):
    args = parser.parse_args(argv)
    out = io.StringIO()
    code = partition_cli.run(args, adapter, out=out)
    return code, out.getvalue()


def test_status_lists_every_operation(parser, adapter):
    code, output = _run(parser, adapter, ["partition", "status"])
    assert code == partition_cli.EXIT_ACTION
    for operation in partition_cli.PartitionOperation:
        assert operation.value in output


def test_status_json_is_machine_readable(parser, adapter):
    code, output = _run(parser, adapter, ["partition", "status", "--format", "json"])
    assert code == partition_cli.EXIT_ACTION
    payload = json.loads(output)
    assert payload["dialect"] == "Dummy"
    assert {row["operation"] for row in payload["operations"]} == {
        operation.value for operation in partition_cli.PartitionOperation
    }


def test_list_without_metadata_support_says_so(parser, adapter):
    code, output = _run(parser, adapter, ["partition", "list", "--table", "events"])
    assert code == partition_cli.EXIT_NO_ACTION
    assert "cannot read partition metadata" in output


def test_a_structurally_absent_operation_is_not_a_refusal(parser, adapter):
    code, output = _run(
        parser,
        adapter,
        ["partition", "plan", "--table", "events", "--op", "coalesce", "--strategy", "RANGE"],
    )
    assert code == partition_cli.EXIT_ABSENT
    assert "structurally absent" in output


def test_json_plan_keeps_the_common_envelope(parser, adapter):
    code, output = _run(
        parser,
        adapter,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            "coalesce",
            "--strategy",
            "RANGE",
            "--format",
            "json",
        ],
    )
    assert code == partition_cli.EXIT_ABSENT
    payload = json.loads(output)
    assert payload == {
        "operation": "coalesce",
        "table": "events",
        "implemented": False,
    }


def test_a_missing_strategy_is_a_usage_error(parser, adapter):
    code, output = _run(
        parser, adapter, ["partition", "plan", "--table", "events", "--op", "build"]
    )
    assert code == partition_cli.EXIT_USAGE
    assert "no partition strategy" in output


def test_an_unknown_operation_is_rejected_by_the_parser(parser):
    with pytest.raises(SystemExit):
        parser.parse_args(
            ["partition", "plan", "--table", "events", "--op", "not-an-operation"]
        )


def test_apply_without_confirmation_does_not_execute(parser, adapter, monkeypatch):
    executed = []
    monkeypatch.setattr(
        DummyBackend, "execute", lambda self, *a, **k: executed.append(a), raising=False
    )
    code, output = _run(
        parser,
        adapter,
        [
            "partition",
            "apply",
            "--table",
            "events",
            "--op",
            "table_drop",
            "--strategy",
            "RANGE",
        ],
    )
    # The whole-table drop is valued, but without --yes nothing is executed.
    assert code == partition_cli.EXIT_USAGE
    assert "pass --yes" in output
    assert executed == []

def test_an_equivalent_answer_is_annotated(parser, adapter, monkeypatch):
    """A valued chain without the direct engine verb says so."""
    monkeypatch.setattr(partition_cli, "_probe", lambda dialect, operation: False)
    code, output = _run(
        parser, adapter, ["partition", "plan", "--table", "events", "--op", "table_drop", "--strategy", "RANGE"]
    )
    assert code == partition_cli.EXIT_ACTION
    assert "equivalent mechanism" in output


def test_json_marks_direct_and_equivalent_support(parser, adapter, monkeypatch):
    monkeypatch.setattr(partition_cli, "_probe", lambda dialect, operation: False)
    code, output = _run(
        parser,
        adapter,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            "table_drop",
            "--strategy",
            "RANGE",
            "--format",
            "json",
        ],
    )
    assert code == partition_cli.EXIT_ACTION
    payload = json.loads(output)
    assert payload["direct_support"] is False
    assert payload["equivalent_support"] is True


class _RefusedAnswer:
    """The smallest refused answer: no chain, one alternative, one reason."""

    status = SuggestionAnswerStatus.REFUSED
    state = SuggestionValueState.ABSENT
    operations = ()
    alternatives = (PartitionOperation.MERGE,)
    reason = "the engine cannot split this range"
    property_reports = ()


def test_a_refusal_renders_its_alternatives_and_reason():
    dialect = DummyDialect()
    table = Table(dialect, "events")
    payload = partition_cli._answer_payload(
        PartitionOperation.SPLIT, table, _RefusedAnswer(), dialect
    )
    assert payload["alternatives"] == ["merge"]
    assert payload["reason"] == "the engine cannot split this range"

    out = io.StringIO()
    partition_cli._print_answer(payload, out)
    text = out.getvalue()
    assert "alternatives: merge" in text
    assert "reason: the engine cannot split this range" in text


def test_an_answer_without_a_reason_renders_none():
    dialect = DummyDialect()
    payload = partition_cli._answer_payload(
        PartitionOperation.DROP,
        Table(dialect, "events"),
        _ValuedAnswer(),
        dialect,
    )
    assert payload["reason"] == ""
    out = io.StringIO()
    partition_cli._print_answer(payload, out)
    assert "reason:" not in out.getvalue()


class _ValuedAnswer:
    status = SuggestionAnswerStatus.SATISFIED
    state = SuggestionValueState.VALUED
    operations = ()
    alternatives = ()
    property_reports = ()
