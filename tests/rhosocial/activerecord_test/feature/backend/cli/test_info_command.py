# tests/rhosocial/activerecord_test/feature/backend/cli/test_info_command.py
"""Offline contract for the shared ``info`` backend CLI.

Two real dialects are the subjects: Dummy, which has no server at all, and
SQLite, which opens an in-memory database. Between them they cover the two
version sources (simulated and adapted), a connected and an unconnected
backend, and the full set of implemented suggestion protocols.

The assertions are about the contract the command promises: the default card
stays short, a named section prints only itself, the JSON envelope carries
exactly the requested sections, an unknown section is a usage error, the
partition section is the ``partition status`` payload, and every exported
suggestion protocol is explained, listed once, marked supported or not exactly
as ``isinstance`` says, and belongs to exactly one documented family.
"""

from __future__ import annotations

import argparse
import io
import json

import pytest

from rhosocial.activerecord.backend.cli import info as info_cli
from rhosocial.activerecord.backend.cli import partition as partition_cli
from rhosocial.activerecord.backend.dialect.capabilities import suggestion_protocols
from rhosocial.activerecord.backend.dialect.protocols import (
    CTESupport,
    JoinSupport,
    WindowFunctionSupport,
)
from rhosocial.activerecord.backend.impl.dummy.backend import DummyBackend
from rhosocial.activerecord.backend.impl.sqlite.cli.connection import (
    create_backend_from_memory,
)
from rhosocial.activerecord.backend.impl.sqlite.protocols import (
    SQLiteExtensionSupport,
    SQLitePragmaSupport,
)

# ---------------------------------------------------------------------------
# adapters -- the smallest honest one per backend
# ---------------------------------------------------------------------------
DUMMY_PROTOCOL_FAMILIES = {
    "Query Features": [WindowFunctionSupport, CTESupport],
    "JOIN Support": [JoinSupport],
}

SQLITE_PROTOCOL_FAMILIES = {
    "Query Features": [WindowFunctionSupport, CTESupport],
    "JOIN Support": [JoinSupport],
}


class DummyInfoAdapter:
    """A server-less adapter: no connection, a simulated version."""

    def add_connection_args(self, parser):
        parser.add_argument("--fake-connection", default=None)

    def open_backend(self, args):
        return DummyBackend()

    def protocol_families(self):
        return DUMMY_PROTOCOL_FAMILIES

    def vendor_protocols(self):
        return []

    def version_arg(self, parser):
        parser.add_argument("--version", default=None)


class SQLiteInfoAdapter:
    """A connected adapter: an in-memory database, the real engine version."""

    def add_connection_args(self, parser):
        parser.add_argument("--db-file", default=None)

    def open_backend(self, args):
        return create_backend_from_memory()

    def protocol_families(self):
        return SQLITE_PROTOCOL_FAMILIES

    def vendor_protocols(self):
        return [SQLiteExtensionSupport, SQLitePragmaSupport]

    def version_arg(self, parser):
        parser.add_argument("--version", default=None)


ADAPTERS = {"dummy": DummyInfoAdapter, "sqlite": SQLiteInfoAdapter}


@pytest.fixture(params=sorted(ADAPTERS))
def adapter(request):
    return ADAPTERS[request.param]()


@pytest.fixture
def parser(adapter):
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    info_cli.register(subparsers, adapter)
    return root


def _run(parser, adapter, argv):
    args = parser.parse_args(["info", *argv])
    out = io.StringIO()
    code = info_cli.run(args, adapter, out=out)
    return code, out.getvalue()


def _json(parser, adapter, argv):
    code, output = _run(parser, adapter, [*argv, "-o", "json"])
    assert code == info_cli.EXIT_ACTION
    return json.loads(output)


# ---------------------------------------------------------------------------
# the default identity card
# ---------------------------------------------------------------------------
def test_the_default_card_is_short_and_identifies_the_backend(parser, adapter):
    code, output = _run(parser, adapter, [])
    assert code == info_cli.EXIT_ACTION
    lines = [line for line in output.splitlines() if line.strip()]
    assert len(lines) <= 10, "the identity card must stay short:\n" + output
    for label in (
        "backend:",
        "dialect:",
        "version:",
        "connection:",
        "protocol families:",
        "capability groups:",
        "partition:",
    ):
        assert label in output, f"the card omits {label}:\n{output}"


def test_the_card_version_names_its_source(parser, adapter):
    code, output = _run(parser, adapter, [])
    assert code == info_cli.EXIT_ACTION
    expected = (
        "adapted from a live server" if isinstance(adapter, SQLiteInfoAdapter) else "simulated"
    )
    assert expected in output


def test_the_card_as_json_is_one_identity_object(parser, adapter):
    card = _json(parser, adapter, [])
    assert set(card) == {"backend", "dialect", "version", "connection", "counts", "partition"}
    assert card["counts"]["protocol_families"] == len(adapter.protocol_families()) + (
        1 if adapter.vendor_protocols() else 0
    )
    partition = _json(parser, adapter, ["partition"])["partition"]
    assert card["partition"]["operations"] == len(partition["operations"])
    assert card["partition"]["implemented"] == sum(
        1 for row in partition["operations"] if row["implemented"]
    )


# ---------------------------------------------------------------------------
# named sections
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("section", info_cli.SECTIONS)
def test_each_named_section_prints_something(parser, adapter, section):
    code, output = _run(parser, adapter, [section])
    assert code == info_cli.EXIT_ACTION
    assert output.strip(), f"{section} printed nothing"


def test_the_version_section_reports_the_tuple_and_source(parser, adapter):
    section = _json(parser, adapter, ["version"])["version"]
    assert section["source"] in ("simulated", "adapted")
    assert len(section["tuple"]) == 3
    assert section["version"] == ".".join(str(part) for part in section["tuple"])


def test_version_override_is_simulated_even_when_connected(parser, adapter):
    section = _json(parser, adapter, ["version", "--version", "9.8.7"])["version"]
    assert section == {"version": "9.8.7", "tuple": [9, 8, 7], "source": "simulated"}


def test_the_connection_section_reports_the_target_without_secrets(parser, adapter):
    connection = _json(parser, adapter, ["connection"])["connection"]
    assert connection["target"]
    assert "password" not in connection
    assert "secret" not in json.dumps(connection).lower()


def test_the_json_envelope_holds_only_the_requested_sections(parser, adapter):
    payload = _json(parser, adapter, ["connection", "version"])
    assert list(payload) == ["version", "connection"], (
        "sections must print in canonical order and nothing else may appear"
    )


@pytest.mark.parametrize("argv", (["all"], ["--all"]))
def test_all_expands_to_every_section(parser, adapter, argv):
    payload = _json(parser, adapter, argv)
    assert list(payload) == list(info_cli.SECTIONS)


@pytest.mark.parametrize("argv", (["bogus"], ["--bogus"]))
def test_an_unknown_section_or_flag_is_a_usage_error(parser, adapter, argv):
    with pytest.raises(SystemExit) as excinfo:
        args = parser.parse_args(["info", *argv])
        info_cli.run(args, adapter, out=io.StringIO())
    assert excinfo.value.code == 2


# ---------------------------------------------------------------------------
# capabilities and protocols
# ---------------------------------------------------------------------------
def test_a_capability_group_can_be_selected(parser, adapter):
    full = _json(parser, adapter, ["capabilities"])["capabilities"]
    group = next(iter(full["groups"]))
    selected = _json(parser, adapter, ["capabilities", "--group", group])["capabilities"]
    assert list(selected["groups"]) == [group]
    assert selected["missing_groups"] == []
    assert selected["totals"]["groups"] == 1


def test_an_unknown_capability_group_is_reported_not_dropped(parser, adapter):
    code, output = _run(parser, adapter, ["capabilities", "--group", "generic:not-a-group"])
    assert code == info_cli.EXIT_ACTION
    assert "not supported by this backend: group generic:not-a-group" in output


def test_capability_member_detail_needs_double_verbose(parser, adapter):
    plain = _json(parser, adapter, ["capabilities"])["capabilities"]
    detailed = _json(parser, adapter, ["capabilities", "-vv"])["capabilities"]
    assert all("member_detail" not in stats for stats in plain["groups"].values())
    assert any("member_detail" in stats for stats in detailed["groups"].values())


def test_capability_differences_are_listed_at_verbose(parser, adapter):
    plain = _run(parser, adapter, ["capabilities"])[1]
    verbose = _run(parser, adapter, ["capabilities", "-v"])[1]
    assert "differences from the shared vocabulary:" not in plain
    assert "differences from the shared vocabulary:" in verbose


def test_a_protocol_family_can_be_selected(parser, adapter):
    full = _json(parser, adapter, ["protocols"])["protocols"]
    family = next(iter(full["families"]))
    selected = _json(parser, adapter, ["protocols", "--family", family])["protocols"]
    assert list(selected["families"]) == [family]
    assert selected["missing_families"] == []


def test_an_unknown_protocol_family_is_reported_not_dropped(parser, adapter):
    code, output = _run(parser, adapter, ["protocols", "--family", "No Such Family"])
    assert code == info_cli.EXIT_ACTION
    assert "not supported by this backend: family No Such Family" in output


def test_protocol_member_detail_is_hidden_by_default(parser, adapter):
    plain = _json(parser, adapter, ["protocols"])["protocols"]
    detailed = _json(parser, adapter, ["protocols", "-v"])["protocols"]
    plain_entries = [entry for family in plain["families"].values() for entry in family.values()]
    detailed_entries = [
        entry for family in detailed["families"].values() for entry in family.values()
    ]
    assert all("methods" not in entry for entry in plain_entries)
    assert any("methods" in entry for entry in detailed_entries)


def test_vendor_protocols_get_their_own_family(parser, adapter):
    section = _json(parser, adapter, ["protocols"])["protocols"]
    if isinstance(adapter, SQLiteInfoAdapter):
        assert "SQLite-specific" in section["families"]
        assert section["families"]["SQLite-specific"]


# ---------------------------------------------------------------------------
# partition
# ---------------------------------------------------------------------------
def test_the_partition_section_equals_the_partition_cli_payload(parser, adapter):
    backend = adapter.open_backend(argparse.Namespace())
    try:
        expected = partition_cli._status_payload(backend.dialect)
    finally:
        backend.disconnect()
    payload = _json(parser, adapter, ["partition"])
    assert payload["partition"] == expected


# ---------------------------------------------------------------------------
# suggestions
# ---------------------------------------------------------------------------
def _suggestion_entries(payload):
    return [entry for entries in payload["families"].values() for entry in entries]


def test_suggestions_list_every_exported_protocol_exactly_once(parser, adapter):
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    listed = [entry["protocol"] for entry in _suggestion_entries(payload)]
    assert sorted(listed) == sorted(protocol.__name__ for protocol in suggestion_protocols())
    assert len(listed) == len(set(listed))


def test_suggestion_support_markers_match_isinstance(parser, adapter):
    backend = adapter.open_backend(argparse.Namespace())
    try:
        expected = {
            protocol.__name__: isinstance(backend.dialect, protocol)
            for protocol in suggestion_protocols()
        }
    finally:
        backend.disconnect()
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    for entry in _suggestion_entries(payload):
        assert entry["supported"] is expected[entry["protocol"]]


def test_suggestions_are_grouped_and_explained(parser, adapter):
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    assert payload["families"], "every exported protocol belongs to a family"
    for category, entries in payload["families"].items():
        assert category in info_cli.SUGGESTION_CATEGORY_ORDER
        assert entries
        for entry in entries:
            assert entry["explanation"]
            assert "\n" not in entry["explanation"]

    code, text = _run(parser, adapter, ["suggestions"])
    assert code == info_cli.EXIT_ACTION
    for category, entries in payload["families"].items():
        count = payload["counts"][category]
        assert "{0} ({1}/{2} supported".format(
            category, count["supported"], count["total"]
        ) in text
        for entry in entries:
            marker = "[supported]" if entry["supported"] else "[unsupported]"
            assert entry["protocol"] in text
            assert marker in text


def test_suggestion_json_shape_has_counts_per_family(parser, adapter):
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    assert set(payload) == {"families", "counts"}
    grouped = info_cli.group_suggestion_protocols(suggestion_protocols())
    assert list(payload["families"]) == [
        category for category in info_cli.SUGGESTION_CATEGORY_ORDER if category in grouped
    ]
    assert set(payload["counts"]) == set(payload["families"])
    for category, entries in payload["families"].items():
        for entry in entries:
            assert set(entry) == {"protocol", "supported", "explanation"}
            assert isinstance(entry["supported"], bool)
        assert payload["counts"][category] == {
            "supported": sum(1 for entry in entries if entry["supported"]),
            "total": len(entries),
        }


def test_within_a_family_supported_entries_come_first_then_alphabetical(parser, adapter):
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    for entries in payload["families"].values():
        keys = [(not entry["supported"], entry["protocol"]) for entry in entries]
        assert keys == sorted(keys)


def test_unsupported_protocols_are_listed_too(parser, adapter):
    payload = _json(parser, adapter, ["suggestions"])["suggestions"]
    assert any(not entry["supported"] for entry in _suggestion_entries(payload))


def test_a_family_with_no_supported_member_is_still_printed():
    class NoSuggestions:
        name = "none"

    payload = info_cli._suggestions_payload(NoSuggestions())
    assert payload["families"]
    assert set(payload["families"]) <= set(info_cli.SUGGESTION_CATEGORY_ORDER)
    assert all(count["supported"] == 0 for count in payload["counts"].values())
    out = io.StringIO()
    info_cli._print_suggestions(payload, out)
    text = out.getvalue()
    for category in payload["families"]:
        assert category + " (0/" in text
    assert "none supported" in text


def test_every_suggestion_protocol_has_a_one_line_explanation():
    protocols = suggestion_protocols()
    assert protocols
    for protocol in protocols:
        # Read the class body, not getattr: a protocol without its own
        # docstring would inherit Protocol's and explain nothing.
        doc = vars(protocol).get("__doc__")
        assert doc and doc.strip(), f"{protocol.__name__} has no explanation"
        first = doc.strip().splitlines()[0]
        assert first.strip() == first
        assert "SuggestionSupport" not in first


def test_every_exported_suggestion_protocol_is_in_exactly_one_family():
    protocols = suggestion_protocols()
    grouped = info_cli.group_suggestion_protocols(protocols)
    names = [protocol.__name__ for members in grouped.values() for protocol in members]
    assert len(names) == len(set(names)) == len(protocols)
    assert set(names) == {protocol.__name__ for protocol in protocols}


def test_the_table_lifecycle_family_holds_create_drop_and_alter():
    """The three table-lifecycle protocols share one documented family."""
    grouped = info_cli.group_suggestion_protocols(suggestion_protocols())
    assert {protocol.__name__ for protocol in grouped["Table lifecycle"]} == {
        "CreateTableSuggestionSupport",
        "DropTableSuggestionSupport",
        "AlterTableSuggestionSupport",
        "TableReshapeSuggestionSupport",
        "TableSwapSuggestionSupport",
        "DataCopySuggestionSupport",
    }
    assert "Other" not in grouped


def test_a_suggestion_section_with_nothing_implemented_says_so():
    out = io.StringIO()
    info_cli._print_suggestions({}, out)
    assert "not supported by this backend" in out.getvalue()
