# tests/rhosocial/activerecord_test/feature/backend/sqlite/cli/test_cli_info.py
"""The SQLite ``info`` command speaks the shared vocabulary.

The command itself is the shared implementation; this module asserts the
SQLite adapter fills its slots correctly and that the contract a caller relies
on holds: the default card stays short, a named section prints only itself,
the JSON envelope carries exactly the requested sections, a filter that selects
nothing is reported rather than dropped, and an unknown section is a usage
error. SQLite's own protocols are printed as ``SQLite-specific``, and every
partition probe is honestly answered False.
"""

from __future__ import annotations

import argparse
import json

import pytest

from rhosocial.activerecord.backend.cli import info as info_cli
from rhosocial.activerecord.backend.cli import partition as partition_cli
from rhosocial.activerecord.backend.impl.sqlite.cli import info as info_mod

pytestmark = [pytest.mark.feature]


@pytest.fixture
def parser():
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    info_mod.create_parser(subparsers)
    return root


def _run(parser, capsys, argv):
    args = parser.parse_args(["info", *argv])
    code = info_mod.handle(args)
    return code, capsys.readouterr().out


def _json(parser, capsys, argv):
    code, output = _run(parser, capsys, [*argv, "-o", "json"])
    assert code == info_cli.EXIT_ACTION
    return json.loads(output)


# ---------------------------------------------------------------------------
# the adapter's mapping
# ---------------------------------------------------------------------------
def test_every_family_group_names_protocols():
    families = info_mod.ADAPTER.protocol_families()
    assert families
    for name, protocols in families.items():
        assert protocols, f"{name} is empty"


def test_vendor_protocols_are_sqlites_own():
    vendor = info_mod.ADAPTER.vendor_protocols()
    assert vendor
    assert all(
        protocol.__module__.startswith("rhosocial.activerecord.backend.impl.sqlite.")
        for protocol in vendor
    )


def test_a_vendor_protocol_is_not_repeated_as_a_family_member():
    vendor = set(info_mod.ADAPTER.vendor_protocols())
    families = info_mod.ADAPTER.protocol_families()
    repeated = {
        protocol for protocols in families.values() for protocol in protocols if protocol in vendor
    }
    assert not repeated


# ---------------------------------------------------------------------------
# the default identity card
# ---------------------------------------------------------------------------
def test_the_default_card_is_short_and_identifies_the_backend(parser, capsys):
    code, output = _run(parser, capsys, [])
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
    assert "SQLite" in output


def test_the_card_version_is_adapted_from_the_live_engine(parser, capsys):
    code, output = _run(parser, capsys, [])
    assert code == info_cli.EXIT_ACTION
    assert "adapted from a live server" in output


def test_the_card_as_json_is_one_identity_object(parser, capsys):
    card = _json(parser, capsys, [])
    assert set(card) == {"backend", "dialect", "version", "connection", "counts", "partition"}
    assert card["backend"] == "SQLite"
    assert card["connection"]["connected"] is True
    assert card["counts"]["protocol_families"] == len(info_mod.ADAPTER.protocol_families()) + (
        1 if info_mod.ADAPTER.vendor_protocols() else 0
    )
    partition = _json(parser, capsys, ["partition"])["partition"]
    assert card["partition"]["operations"] == len(partition["operations"])
    assert card["partition"]["implemented"] == sum(
        1 for row in partition["operations"] if row["implemented"]
    )


# ---------------------------------------------------------------------------
# named sections
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("section", info_cli.SECTIONS)
def test_each_named_section_prints_something(parser, capsys, section):
    code, output = _run(parser, capsys, [section])
    assert code == info_cli.EXIT_ACTION
    assert output.strip(), f"{section} printed nothing"


def test_the_version_section_reports_the_tuple_and_source(parser, capsys):
    section = _json(parser, capsys, ["version"])["version"]
    assert section["source"] == "adapted"
    assert len(section["tuple"]) == 3
    assert section["version"] == ".".join(str(part) for part in section["tuple"])


def test_version_override_is_simulated_even_when_connected(parser, capsys):
    section = _json(parser, capsys, ["version", "--version", "9.8.7"])["version"]
    assert section == {"version": "9.8.7", "tuple": [9, 8, 7], "source": "simulated"}


def test_the_connection_section_reports_the_target_without_secrets(parser, capsys):
    connection = _json(parser, capsys, ["connection"])["connection"]
    assert connection["target"] == "memory"
    assert connection["connected"] is True
    assert "password" not in connection
    assert "secret" not in json.dumps(connection).lower()


def test_the_json_envelope_holds_only_the_requested_sections(parser, capsys):
    payload = _json(parser, capsys, ["connection", "version"])
    assert list(payload) == [
        "version",
        "connection",
    ], "sections must print in canonical order and nothing else may appear"


@pytest.mark.parametrize("argv", (["all"], ["--all"]))
def test_all_expands_to_every_section(parser, capsys, argv):
    payload = _json(parser, capsys, argv)
    assert list(payload) == list(info_cli.SECTIONS)


@pytest.mark.parametrize("argv", (["bogus"], ["--bogus"]))
def test_an_unknown_section_or_flag_is_a_usage_error(parser, capsys, argv):
    with pytest.raises(SystemExit) as excinfo:
        args = parser.parse_args(["info", *argv])
        info_mod.handle(args)
    assert excinfo.value.code == 2


# ---------------------------------------------------------------------------
# capabilities and protocols
# ---------------------------------------------------------------------------
def test_a_capability_group_can_be_selected(parser, capsys):
    full = _json(parser, capsys, ["capabilities"])["capabilities"]
    group = next(iter(full["groups"]))
    selected = _json(parser, capsys, ["capabilities", "--group", group])["capabilities"]
    assert list(selected["groups"]) == [group]
    assert selected["missing_groups"] == []
    assert selected["totals"]["groups"] == 1


def test_an_unknown_capability_group_is_reported_not_dropped(parser, capsys):
    code, output = _run(parser, capsys, ["capabilities", "--group", "generic:not-a-group"])
    assert code == info_cli.EXIT_ACTION
    assert "not supported by this backend: group generic:not-a-group" in output


def test_a_protocol_family_can_be_selected(parser, capsys):
    full = _json(parser, capsys, ["protocols"])["protocols"]
    family = next(iter(full["families"]))
    selected = _json(parser, capsys, ["protocols", "--family", family])["protocols"]
    assert list(selected["families"]) == [family]
    assert selected["missing_families"] == []


def test_an_unknown_protocol_family_is_reported_not_dropped(parser, capsys):
    code, output = _run(parser, capsys, ["protocols", "--family", "No Such Family"])
    assert code == info_cli.EXIT_ACTION
    assert "not supported by this backend: family No Such Family" in output


def test_vendor_protocols_get_their_own_family(parser, capsys):
    section = _json(parser, capsys, ["protocols"])["protocols"]
    assert "SQLite-specific" in section["families"]
    assert set(section["families"]["SQLite-specific"]) == {
        protocol.__name__ for protocol in info_mod.VENDOR_PROTOCOLS
    }


# ---------------------------------------------------------------------------
# partition
# ---------------------------------------------------------------------------
def test_the_partition_section_equals_the_partition_cli_payload(parser, capsys):
    backend = info_mod.ADAPTER.open_backend(argparse.Namespace())
    try:
        expected = partition_cli._status_payload(backend.dialect)
    finally:
        backend.disconnect()
    payload = _json(parser, capsys, ["partition"])["partition"]
    assert payload == expected


def test_sqlite_answers_every_partition_probe_with_false(parser, capsys):
    payload = _json(parser, capsys, ["partition"])["partition"]
    assert payload["dialect"] == "SQLite"
    assert payload["operations"]
    assert not any(row["probe_value"] for row in payload["operations"])


# ---------------------------------------------------------------------------
# suggestions
# ---------------------------------------------------------------------------
def test_suggestions_are_grouped_by_the_documented_families(parser, capsys):
    payload = _json(parser, capsys, ["suggestions"])["suggestions"]
    families = payload["families"]
    assert families, "SQLite implements suggestion protocols"
    for category, entries in families.items():
        assert category in info_cli.SUGGESTION_CATEGORY_ORDER
        assert entries
        for entry in entries:
            assert entry["explanation"]
            assert "\n" not in entry["explanation"]

    counts = payload["counts"]
    assert counts
    for category, family_counts in counts.items():
        assert category in families
        assert family_counts["total"] == len(families[category])
        assert 0 <= family_counts["supported"] <= family_counts["total"]

    code, text = _run(parser, capsys, ["suggestions"])
    assert code == info_cli.EXIT_ACTION
    for category in families:
        supported = counts[category]["supported"]
        total = counts[category]["total"]
        assert f"{category} ({supported}/{total} supported):" in text
