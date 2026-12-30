# src/rhosocial/activerecord/backend/cli/info.py
"""Shared implementation of the backend CLIs' ``info`` command.

Every backend's ``info`` answers the same questions about itself, but the
answers come from that backend's own dialect. This module owns the vocabulary,
the section selection, the formatting and the exit codes; a backend supplies an
:class:`InfoCliAdapter` with its connection flags, backend factory, capability
protocol families, vendor protocols and ``--version`` flag.

The default invocation is a short identity card. Named sections are selected
positionally -- ``version``, ``connection``, ``capabilities``, ``protocols``,
``partition``, ``suggestions`` -- or all at once with ``all`` / ``--all``. The
JSON envelope carries exactly the requested sections and nothing else, so a
caller can ask one question and parse one answer.

Capabilities come from the shared capability surface (``describe_dialect``);
partition reports the dialect's operations, capability probes and suggestion
protocols; suggestions are grouped by the documented suggestion families and
explained by each protocol's one-line docstring.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Callable, Dict, Iterable, List, Optional, Protocol, Sequence, TextIO, Tuple

from ..dialect.capabilities import (
    create_capability_report,
    check_protocol_support,
    classify_origin,
    suggestion_protocols,
)
from ..dialect.capability_surface import CLASSIFICATION_GATE, describe_dialect
from ..dialect.protocols import (
    PartitionMaintenanceSupport,
    SubpartitionMaintenanceSupport,
)
from ..suggestion import PartitionOperation, protocols as suggestion_protocol_types

# ---------------------------------------------------------------------------
# section vocabulary
# ---------------------------------------------------------------------------
SECTION_VERSION = "version"
SECTION_CONNECTION = "connection"
SECTION_CAPABILITIES = "capabilities"
SECTION_PROTOCOLS = "protocols"
SECTION_PARTITION = "partition"
SECTION_SUGGESTIONS = "suggestions"

#: Everything a caller may ask for, in the order the report prints it.
SECTIONS: Tuple[str, ...] = (
    SECTION_VERSION,
    SECTION_CONNECTION,
    SECTION_CAPABILITIES,
    SECTION_PROTOCOLS,
    SECTION_PARTITION,
    SECTION_SUGGESTIONS,
)

#: The positional word that expands to every section.
ALL_SECTIONS = "all"

SECTION_CHOICES: Tuple[str, ...] = SECTIONS + (ALL_SECTIONS,)


class _SectionAction(argparse.Action):
    """Validate SECTION values one by one.

    argparse's own ``choices`` check also rejects the empty list that
    ``nargs='*'`` produces on Python 3.9; validating inside the action leaves
    the empty case alone while an unknown word still raises the usual
    ``SystemExit(2)`` at parse time.
    """

    def __call__(self, parser, namespace, values, option_string=None):
        unknown = [value for value in values if value not in SECTION_CHOICES]
        if unknown:
            raise argparse.ArgumentError(
                self,
                "invalid choice: {0!r} (choose from {1})".format(
                    unknown[0], ", ".join(repr(choice) for choice in SECTION_CHOICES)
                ),
            )
        # This action is registered for the ``sections`` positional only, so the
        # destination is a declared member of the namespace.
        namespace.sections = list(values)

#: Exit code for a normal answer. ``argparse`` exits 2 on an unknown section or
#: flag, and this command has no other failure code of its own.
EXIT_ACTION = 0
#: A caller error: an unknown section or an unusable flag combination.
EXIT_USAGE = 2

# ---------------------------------------------------------------------------
# adapter
# ---------------------------------------------------------------------------


class InfoCliAdapter(Protocol):
    """What one backend CLI supplies to the shared info command.

    A backend adapter is deliberately small: it knows how to reach its own
    server, which capability protocols it groups into families, which protocols
    are its own, and how its ``--version`` flag is spelled. Everything the
    command prints is derived from the backend and dialect it returns.
    """

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add the backend's connection flags to *parser*."""

    def open_backend(self, args: argparse.Namespace) -> Any:
        """Return a backend for *args* (the caller disconnects it).

        A backend that can describe itself without a server returns an
        unconnected instance; one that needs a connection connects here. The
        shared command never assumes either.
        """

    def protocol_families(self) -> Dict[str, List[type]]:
        """Return the display family name -> capability protocol classes."""

    def vendor_protocols(self) -> List[type]:
        """Return this backend's own capability protocols (never core's)."""

    def version_arg(self, parser: argparse.ArgumentParser) -> None:
        """Add the ``--version`` flag (a simulated server version) to *parser*."""


def register(
    subparsers: Any,
    adapter: InfoCliAdapter,
    *,
    extra: Optional[Callable[[argparse.ArgumentParser, InfoCliAdapter], None]] = None,
) -> argparse.ArgumentParser:
    """Register the ``info`` command and return its parser.

    ``extra`` is a callable ``(parser, adapter) -> None`` through which a
    backend adds flags of its own (a console style, a log level) without this
    module having to know them.
    """
    parser = subparsers.add_parser(
        "info",
        help="Describe this backend, its capabilities and its suggestions",
        description=(
            "With no section, print a short identity card. Name sections to "
            "print them: " + ", ".join(SECTIONS) + ", or all."
        ),
        epilog="""Examples:
  %(prog)s                              identity card
  %(prog)s version connection           two sections
  %(prog)s capabilities --group generic:cte -v
  %(prog)s protocols --family Query\\ Features
  %(prog)s suggestions -o json
  %(prog)s --all -vv""",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "sections",
        nargs="*",
        action=_SectionAction,
        metavar="SECTION",
        help="Sections to print: " + ", ".join(SECTION_CHOICES),
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="all_sections",
        help="Print every section (same as the positional 'all')",
    )
    parser.add_argument(
        "-o",
        "--output",
        "--format",
        dest="format",
        choices=("table", "json"),
        default="table",
        help="Output format (default: table)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase verbosity: -v adds member detail, -vv adds origins.",
    )
    parser.add_argument(
        "--group",
        action="append",
        default=[],
        metavar="NAME",
        help="Capability group to show (repeatable; formal group name, e.g. generic:cte)",
    )
    parser.add_argument(
        "--family",
        action="append",
        default=[],
        metavar="NAME",
        help="Protocol family to show (repeatable)",
    )
    adapter.add_connection_args(parser)
    adapter.version_arg(parser)
    if extra is not None:
        extra(parser, adapter)
    return parser


# ---------------------------------------------------------------------------
# suggestion families
# ---------------------------------------------------------------------------
#: The documented suggestion families, in report order. The names are the ones
#: the backend-suggestions documentation already uses; this table assigns each
#: exported protocol to exactly one of them so the info report and the docs
#: cannot grow two taxonomies.
SUGGESTION_CATEGORY_ORDER: Tuple[str, ...] = (
    "Data types",
    "Functions",
    "Generated key",
    "DML write-back",
    "Table lifecycle",
    "Partition DDL",
    "Migration change points",
    "Efficiency advice",
    "Table-level options",
    "Other",
)

#: Explicit family membership. Partition-lifecycle protocols are matched by
#: their ``Partition`` prefix instead of being listed one by one, so a new
#: partition verb joins Partition DDL without a second edit.
_SUGGESTION_CATEGORY_MEMBERS: Dict[str, Tuple[str, ...]] = {
    "Data types": (
        "DataTypeSuggestionSupport",
        "ColumnTypeSuggestionSupport",
        "DataAdapterSuggestionSupport",
    ),
    "Functions": (
        "FunctionSuggestionSupport",
        "StringConcatenationSuggestionSupport",
    ),
    "Generated key": ("GeneratedKeySuggestionSupport",),
    "DML write-back": (
        "DMLReturningSuggestionSupport",
        "UpsertSuggestionSupport",
    ),
    "Table lifecycle": (
        "CreateTableSuggestionSupport",
        "DropTableSuggestionSupport",
        "AlterAddColumnSuggestionSupport",
        "AlterDropColumnSuggestionSupport",
        "AlterRenameColumnSuggestionSupport",
        "AlterModifyColumnSuggestionSupport",
        "AlterReorderColumnSuggestionSupport",
        "AlterAddIndexSuggestionSupport",
        "AlterDropIndexSuggestionSupport",
        "AlterRenameIndexSuggestionSupport",
        "AlterAddConstraintSuggestionSupport",
        "AlterDropConstraintSuggestionSupport",
        "AlterRenameConstraintSuggestionSupport",
        "AlterAddPrimaryKeySuggestionSupport",
        "AlterDropPrimaryKeySuggestionSupport",
        "AlterCommentSuggestionSupport",
        "AlterCreateSequenceSuggestionSupport",
        "AlterDropSequenceSuggestionSupport",
        "AlterAlterSequenceSuggestionSupport",
        "AlterPartitionSuggestionSupport",
        "AlterTableOptionsSuggestionSupport",
        "AlterRenameTableSuggestionSupport",
        "TableReshapeSuggestionSupport",
        "TableSwapSuggestionSupport",
        "DataCopySuggestionSupport",
    ),
    "Migration change points": (
        "ColumnReorderSuggestionSupport",
        "TableIndexChangeSuggestionSupport",
        "TableConstraintChangeSuggestionSupport",
        "PartitionSchemeChangeSuggestionSupport",
    ),
    "Efficiency advice": (
        "BatchLimitsSuggestionSupport",
        "ExplainFormatSuggestionSupport",
        "IndexTypeSuggestionSupport",
        "IsolationLevelsSuggestionSupport",
    ),
    "Table-level options": (
        "CreateTableLayoutSuggestionSupport",
        "StorageEngineSuggestionSupport",
        "TextEncodingSuggestionSupport",
    ),
    "Other": (),
}


def suggestion_category(protocol_name: str) -> str:
    """The documented family *protocol_name* belongs to.

    A ``Partition*`` protocol is partition DDL unless an explicit entry claims
    it first (the partition scheme change point belongs to the migration
    change points). Anything unmatched is reported under ``Other`` rather than
    silently dropped.
    """
    for category, names in _SUGGESTION_CATEGORY_MEMBERS.items():
        if protocol_name in names:
            return category
    if protocol_name.startswith("Partition"):
        return "Partition DDL"
    return "Other"


def group_suggestion_protocols(
    protocols: Iterable[type],
) -> Dict[str, List[type]]:
    """Group *protocols* by documented family, in report order.

    Empty families are omitted. Every input protocol appears exactly once.
    """
    grouped: Dict[str, List[type]] = {name: [] for name in SUGGESTION_CATEGORY_ORDER}
    for protocol in protocols:
        grouped[suggestion_category(protocol.__name__)].append(protocol)
    return {
        name: sorted(members, key=lambda protocol: protocol.__name__)
        for name, members in grouped.items()
        if members
    }


def _explanation(protocol: type) -> str:
    """The protocol's own one-line English explanation.

    Read from the class body, never from an inherited attribute: a protocol
    without a docstring would otherwise inherit ``Protocol``'s and explain
    nothing.
    """
    doc = vars(protocol).get("__doc__") or ""
    for line in str(doc).strip().splitlines():
        line = line.strip()
        if line:
            return line
    return ""


# ---------------------------------------------------------------------------
# small value helpers
# ---------------------------------------------------------------------------
def _parse_version(text: str) -> Tuple[int, ...]:
    """Parse ``X.Y.Z`` into a tuple, tolerating a short or non-numeric part."""
    values: List[int] = []
    for part in str(text).split(".")[:3]:
        try:
            values.append(int(part))
        except ValueError:
            values.append(0)
    while len(values) < 3:
        values.append(0)
    return tuple(values)


def _version_text(version: Sequence[int]) -> str:
    return ".".join(str(part) for part in version)


def _source_label(source: str) -> str:
    return "adapted from a live server" if source == "adapted" else "simulated"


def _live_version(backend: Any) -> Optional[Tuple[int, ...]]:
    """The server's own version, or ``None`` when it has none to report.

    ``(0, 0, 0)`` is the dummy backend's answer for "no server", so it is not a
    live version. A backend whose probe needs a connection it does not have
    raises, which is equally "no live version".
    """
    try:
        version = backend.get_server_version()
    except Exception:  # noqa: BLE001 -- no live version is a legitimate answer
        return None
    if not version:
        return None
    resolved = tuple(int(part) for part in version)
    return resolved if any(resolved) else None


def _version_payload(
    args: argparse.Namespace, dialect: Any, live: Optional[Tuple[int, ...]]
) -> Dict[str, Any]:
    """The version section: value, tuple and where the value came from.

    ``--version`` is a simulated server version and wins over a live probe; a
    live probe is ``adapted``; otherwise the constructed dialect's own version
    is reported as simulated.
    """
    requested = args.version
    if requested:
        version: Tuple[int, ...] = _parse_version(requested)
        source = "simulated"
    elif live is not None:
        version = live
        source = "adapted"
    else:
        version = tuple(dialect.version or ())
        source = "simulated"
    return {"version": _version_text(version), "tuple": list(version), "source": source}


def _connection_target(host: Any, port: Any, database: Any) -> str:
    """A human-readable connection target with no credentials in it."""
    if port:
        base = "{0}:{1}".format(host or "localhost", port)
        return "{0}/{1}".format(base, database) if database else base
    if database == ":memory:":
        return "memory"
    if database not in (None, ""):
        return str(database)
    return "default"


def _connection_payload(backend: Any) -> Dict[str, Any]:
    """The connection section: target and non-secret parameters.

    Only fields that identify where the connection goes are copied. The
    password and the free-form options mapping are deliberately never read, so
    no secret can reach the report through either.
    """
    config = backend.config
    host = config.host
    port = config.port
    database = config.database
    user = config.username
    driver = config.driver_type

    payload: Dict[str, Any] = {
        "target": _connection_target(host, port, database),
        "connected": backend._connection is not None,
    }
    for key, value in (
        ("driver", driver),
        ("host", host if port else None),
        ("port", port),
        ("database", database),
        ("user", user),
    ):
        if value:
            payload[key] = value
    return payload


# ---------------------------------------------------------------------------
# capability surface
# ---------------------------------------------------------------------------
def _surface_subset(surface: Dict[str, Any], groups: Sequence[str]) -> Dict[str, Any]:
    """Restrict a capability surface to *groups*, recomputing its totals.

    Totals are recomputed rather than carried over: a filtered report that
    still claimed the whole dialect's member count would be wrong in the one
    number a reader checks first. Requested groups the dialect does not have
    are listed apart instead of being dropped.
    """
    if not groups:
        subset = dict(surface)
        subset["missing_groups"] = []
        return subset

    wanted = [group for group in groups if group in surface["groups"]]
    missing = [group for group in groups if group not in surface["groups"]]
    selected = {group: surface["groups"][group] for group in wanted}
    generic = [group for group in surface["generic_groups"] if group in selected]
    specific = [group for group in surface["specific_groups"] if group in selected]
    differences = {
        group: members
        for group, members in surface["differences"].items()
        if group in selected
    }
    return {
        "target": surface["target"],
        "dialect_class": surface["dialect_class"],
        "groups": selected,
        "generic_groups": generic,
        "specific_groups": specific,
        "differences": differences,
        "missing_groups": missing,
        "totals": {
            "groups": len(selected),
            "generic_groups": len(generic),
            "specific_groups": len(specific),
            "members": sum(stats["members"] for stats in selected.values()),
            "reuse": sum(stats["reuse"] for stats in selected.values()),
            "override": sum(stats["override"] for stats in selected.values()),
            "proprietary": sum(stats["proprietary"] for stats in selected.values()),
            "differences": sum(len(members) for members in differences.values()),
        },
    }


def _gated_groups(surface: Dict[str, Any]) -> int:
    """Groups that declare a master gate (open or closed)."""
    return sum(
        1
        for stats in surface["groups"].values()
        if stats["classification"] == CLASSIFICATION_GATE
    )


# ---------------------------------------------------------------------------
# protocol families
# ---------------------------------------------------------------------------
def _protocols_payload(
    dialect: Any, adapter: InfoCliAdapter, families: Sequence[str], verbose: int
) -> Dict[str, Any]:
    """The protocols section: family -> protocol -> support.

    A backend's vendor protocols are appended as ``<Backend>-specific``, which
    is the heading the per-backend info commands already used. Member detail is
    added at ``-v`` and member origins at ``-vv``.
    """
    groups: Dict[str, List[type]] = dict(adapter.protocol_families())
    vendor = list(adapter.vendor_protocols())
    if vendor:
        vendor_family = "{0}-specific".format(dialect.name)
        groups[vendor_family] = list(groups.get(vendor_family, ())) + vendor

    report = create_capability_report(dialect, groups, verbose=0)
    if verbose:
        by_name = {protocol.__name__: protocol for members in groups.values() for protocol in members}
        for family in report.values():
            for protocol_name, entry in family.items():
                methods = check_protocol_support(dialect, by_name[protocol_name])
                entry["methods"] = methods
                if verbose >= 2:
                    entry["method_origins"] = {
                        method: classify_origin(dialect, method) for method in methods
                    }

    if not families:
        return {"dialect": dialect.name, "families": report, "missing_families": []}
    selected = {name: report[name] for name in families if name in report}
    missing = [name for name in families if name not in report]
    return {"dialect": dialect.name, "families": selected, "missing_families": missing}


# ---------------------------------------------------------------------------
# suggestions
# ---------------------------------------------------------------------------
def _suggestions_payload(dialect: Any) -> Dict[str, Any]:
    """Every suggestion protocol, grouped by documented family.

    Each entry records whether *dialect* implements the protocol and the
    protocol's own one-line explanation. Unsupported protocols are listed
    too: a family with no supported member is kept and marked, and a protocol
    with no documented family is reported under ``Other`` rather than hidden.
    Within a family, supported entries come first, then unsupported ones, each
    alphabetical. ``counts`` mirrors the grouping with supported/total per
    family.
    """
    grouped = group_suggestion_protocols(suggestion_protocols())
    families: Dict[str, List[Dict[str, Any]]] = {}
    counts: Dict[str, Dict[str, int]] = {}
    for category, protocols in grouped.items():
        entries = [
            {
                "protocol": protocol.__name__,
                "supported": isinstance(dialect, protocol),
                "explanation": _explanation(protocol),
            }
            for protocol in protocols
        ]
        entries.sort(key=lambda entry: (not entry["supported"], entry["protocol"]))
        families[category] = entries
        counts[category] = {
            "supported": sum(1 for entry in entries if entry["supported"]),
            "total": len(entries),
        }
    return {"families": families, "counts": counts}


# ---------------------------------------------------------------------------
# partition
# ---------------------------------------------------------------------------
#: operation -> (the capability probe that answers whether the engine has the
#: direct statement, the probe itself). ``retention`` and ``table_drop`` have
#: no probe of their own: the CREATE-time clause is no statement of its own,
#: retention is derived from RANGE plus drop, and table_drop is the ordinary
#: table lifecycle.
_OPERATION_PROBES: Dict[str, Tuple[str, Callable[[Any], bool]]] = {
    "add": ("supports_add_partition", lambda dialect: dialect.supports_add_partition()),
    "drop": ("supports_drop_partition", lambda dialect: dialect.supports_drop_partition()),
    "truncate": (
        "supports_truncate_partition",
        lambda dialect: dialect.supports_truncate_partition(),
    ),
    "detach": ("supports_detach_partition", lambda dialect: dialect.supports_detach_partition()),
    "attach": ("supports_attach_partition", lambda dialect: dialect.supports_attach_partition()),
    "exchange": (
        "supports_exchange_partition",
        lambda dialect: dialect.supports_exchange_partition(),
    ),
    "split": ("supports_split_partition", lambda dialect: dialect.supports_split_partition()),
    "merge": ("supports_merge_partition", lambda dialect: dialect.supports_merge_partition()),
    "coalesce": (
        "supports_coalesce_partition",
        lambda dialect: dialect.supports_coalesce_partition(),
    ),
    "remove_partitioning": (
        "supports_remove_partitioning",
        lambda dialect: dialect.supports_remove_partitioning(),
    ),
    "move": ("supports_move_partition", lambda dialect: dialect.supports_move_partition()),
    "analyze": ("supports_analyze_partition", lambda dialect: dialect.supports_analyze_partition()),
    "check": ("supports_check_partition", lambda dialect: dialect.supports_check_partition()),
    "optimize": ("supports_optimize_partition", lambda dialect: dialect.supports_optimize_partition()),
    "rebuild": ("supports_rebuild_partition", lambda dialect: dialect.supports_rebuild_partition()),
    "repair": ("supports_repair_partition", lambda dialect: dialect.supports_repair_partition()),
    "sub_add": (
        "supports_add_subpartition",
        lambda dialect: dialect.supports_add_subpartition(),
    ),
    "sub_drop": (
        "supports_drop_subpartition",
        lambda dialect: dialect.supports_drop_subpartition(),
    ),
    "sub_split": (
        "supports_split_subpartition",
        lambda dialect: dialect.supports_split_subpartition(),
    ),
    "sub_merge": (
        "supports_merge_subpartition",
        lambda dialect: dialect.supports_merge_subpartition(),
    ),
    "sub_move": (
        "supports_move_subpartition",
        lambda dialect: dialect.supports_move_subpartition(),
    ),
    "sub_exchange": (
        "supports_exchange_subpartition",
        lambda dialect: dialect.supports_exchange_subpartition(),
    ),
    "sub_coalesce": (
        "supports_coalesce_subpartition",
        lambda dialect: dialect.supports_coalesce_subpartition(),
    ),
}

#: operation -> the suggestion protocol that declares it. Every member of
#: :class:`PartitionOperation` is named here; a new verb is added here or the
#: report refuses to guess.
_PARTITION_PROTOCOLS: Dict[str, Any] = {
    "build": suggestion_protocol_types.PartitionBuildSuggestionSupport,
    "add": suggestion_protocol_types.PartitionAddSuggestionSupport,
    "drop": suggestion_protocol_types.PartitionDropSuggestionSupport,
    "truncate": suggestion_protocol_types.PartitionTruncateSuggestionSupport,
    "detach": suggestion_protocol_types.PartitionDetachSuggestionSupport,
    "attach": suggestion_protocol_types.PartitionAttachSuggestionSupport,
    "exchange": suggestion_protocol_types.PartitionExchangeSuggestionSupport,
    "split": suggestion_protocol_types.PartitionSplitSuggestionSupport,
    "merge": suggestion_protocol_types.PartitionMergeSuggestionSupport,
    "coalesce": suggestion_protocol_types.PartitionCoalesceSuggestionSupport,
    "remove_partitioning": (
        suggestion_protocol_types.PartitionRemovePartitioningSuggestionSupport
    ),
    "move": suggestion_protocol_types.PartitionMoveSuggestionSupport,
    "analyze": suggestion_protocol_types.PartitionAnalyzeSuggestionSupport,
    "check": suggestion_protocol_types.PartitionCheckSuggestionSupport,
    "optimize": suggestion_protocol_types.PartitionOptimizeSuggestionSupport,
    "rebuild": suggestion_protocol_types.PartitionRebuildSuggestionSupport,
    "repair": suggestion_protocol_types.PartitionRepairSuggestionSupport,
    "retention": suggestion_protocol_types.PartitionRetentionSuggestionSupport,
    "table_drop": suggestion_protocol_types.PartitionTableDropSuggestionSupport,
    "sub_add": suggestion_protocol_types.PartitionSubAddSuggestionSupport,
    "sub_drop": suggestion_protocol_types.PartitionSubDropSuggestionSupport,
    "sub_split": suggestion_protocol_types.PartitionSubSplitSuggestionSupport,
    "sub_merge": suggestion_protocol_types.PartitionSubMergeSuggestionSupport,
    "sub_move": suggestion_protocol_types.PartitionSubMoveSuggestionSupport,
    "sub_exchange": suggestion_protocol_types.PartitionSubExchangeSuggestionSupport,
    "sub_coalesce": suggestion_protocol_types.PartitionSubCoalesceSuggestionSupport,
}


def _partition_protocol(operation: Any) -> Any:
    return _PARTITION_PROTOCOLS[operation.value]


def _partition_probe(dialect: Any, operation: Any) -> Optional[bool]:
    entry = _OPERATION_PROBES.get(operation.value)
    if entry is None:
        return None
    protocol = (
        SubpartitionMaintenanceSupport
        if operation.value.startswith("sub_")
        else PartitionMaintenanceSupport
    )
    if not isinstance(dialect, protocol):
        return None
    return bool(entry[1](dialect))


def _partition_probe_name(operation: Any) -> Optional[str]:
    entry = _OPERATION_PROBES.get(operation.value)
    return entry[0] if entry is not None else None


def _partition_status_payload(dialect: Any) -> Dict[str, Any]:
    """The dialect's partition operations, their probes and protocol support."""
    rows = [
        {
            "operation": operation.value,
            "probe": _partition_probe_name(operation),
            "probe_value": _partition_probe(dialect, operation),
            "implemented": isinstance(dialect, _partition_protocol(operation)),
        }
        for operation in PartitionOperation
    ]
    return {"dialect": dialect.name, "operations": rows}


def _print_partition_status(payload: Dict[str, Any], out: TextIO) -> None:
    print(f"dialect: {payload['dialect']}", file=out)
    print(f"{'operation':22} {'probe':38} {'value':6} protocol", file=out)
    for row in payload["operations"]:
        value = "-" if row["probe_value"] is None else str(row["probe_value"])
        probe = row["probe"] or "-"
        protocol = "implemented" if row["implemented"] else "absent"
        print(f"{row['operation']:22} {probe:38} {value:6} {protocol}", file=out)


# ---------------------------------------------------------------------------
# payload assembly
# ---------------------------------------------------------------------------
def requested_sections(args: argparse.Namespace) -> Tuple[str, ...]:
    """The sections to print, in canonical order, deduplicated.

    An empty result means the identity card. ``all`` and ``--all`` both expand
    to every section.
    """
    selected = set(args.sections or ())
    if args.all_sections or ALL_SECTIONS in selected:
        selected = set(SECTIONS)
    return tuple(section for section in SECTIONS if section in selected)


def _card_payload(
    dialect: Any,
    version: Dict[str, Any],
    connection: Dict[str, Any],
    surface: Dict[str, Any],
    partition: Dict[str, Any],
    adapter: InfoCliAdapter,
) -> Dict[str, Any]:
    operations = partition["operations"]
    return {
        "backend": dialect.name,
        "dialect": type(dialect).__name__,
        "version": version,
        "connection": connection,
        "counts": {
            "protocol_families": len(adapter.protocol_families())
            + (1 if adapter.vendor_protocols() else 0),
            "capability_groups": len(surface["groups"]),
            "gated_groups": _gated_groups(surface),
        },
        "partition": {
            "operations": len(operations),
            "implemented": sum(1 for row in operations if row["implemented"]),
        },
    }


def _build_sections(
    args: argparse.Namespace,
    adapter: InfoCliAdapter,
    backend: Any,
    dialect: Any,
    live: Optional[Tuple[int, ...]],
    sections: Sequence[str],
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    for section in sections:
        if section == SECTION_VERSION:
            payload[section] = _version_payload(args, dialect, live)
        elif section == SECTION_CONNECTION:
            payload[section] = _connection_payload(backend)
        elif section == SECTION_CAPABILITIES:
            surface = describe_dialect(
                dialect, include_member_detail=args.verbose >= 2
            )
            payload[section] = _surface_subset(surface, args.group or ())
        elif section == SECTION_PROTOCOLS:
            payload[section] = _protocols_payload(
                dialect,
                adapter,
                args.family or (),
                args.verbose,
            )
        elif section == SECTION_PARTITION:
            payload[section] = _partition_status_payload(dialect)
        elif section == SECTION_SUGGESTIONS:
            payload[section] = _suggestions_payload(dialect)
    return payload


# ---------------------------------------------------------------------------
# text formatting
# ---------------------------------------------------------------------------
def _print_card(card: Dict[str, Any], out: TextIO) -> None:
    version = card["version"]
    print("backend: {0}".format(card["backend"]), file=out)
    print("dialect: {0}".format(card["dialect"]), file=out)
    print(
        "version: {0} ({1})".format(version["version"], _source_label(version["source"])),
        file=out,
    )
    print("connection: {0}".format(card["connection"]["target"]), file=out)
    print("protocol families: {0}".format(card["counts"]["protocol_families"]), file=out)
    print(
        "capability groups: {0} ({1} gated)".format(
            card["counts"]["capability_groups"], card["counts"]["gated_groups"]
        ),
        file=out,
    )
    print(
        "partition: {0} operations, {1} implemented".format(
            card["partition"]["operations"], card["partition"]["implemented"]
        ),
        file=out,
    )


def _print_version(section: Dict[str, Any], out: TextIO) -> None:
    print("version: {0}".format(section["version"]), file=out)
    print("tuple: {0}".format(tuple(section["tuple"])), file=out)
    print("source: {0}".format(_source_label(section["source"])), file=out)


def _print_connection(section: Dict[str, Any], out: TextIO) -> None:
    print("target: {0}".format(section["target"]), file=out)
    print("connected: {0}".format("yes" if section["connected"] else "no"), file=out)
    for key in ("driver", "host", "port", "database", "user"):
        if key in section:
            print("{0}: {1}".format(key, section[key]), file=out)


def _print_capabilities(section: Dict[str, Any], verbose: int, out: TextIO) -> None:
    totals = section["totals"]
    if not totals["groups"]:
        print("not supported by this backend: no capability groups selected", file=out)
    else:
        print(
            "capabilities: {0} groups ({1} generic, {2} specific); {3} members; "
            "{4} answers differ from the shared vocabulary".format(
                totals["groups"],
                totals["generic_groups"],
                totals["specific_groups"],
                totals["members"],
                totals["differences"],
            ),
            file=out,
        )
        for group in section["generic_groups"] + section["specific_groups"]:
            stats = section["groups"][group]
            switches = stats["switches"]
            tally = "yes={0} no={1}".format(switches["yes"], switches["no"])
            if switches["unresolved"]:
                tally += " unresolved={0}".format(switches["unresolved"])
            gate = ""
            if stats["master_gate"]:
                gate = "  gate={0}={1}".format(stats["master_gate"], stats["gate_open"])
            print(
                "  {0:<38} {1:>4} members  {2}{3}".format(
                    group, stats["members"], tally, gate
                ),
                file=out,
            )
            detail = stats.get("member_detail") or {}
            for name, member in sorted(detail.items()):
                answer = (
                    "unresolved"
                    if member["role"] == "switch" and member["value"] is None
                    else "-"
                    if member["role"] != "switch"
                    else str(member["value"])
                )
                provider = (member["provider"] or "").rsplit(".", 1)[-1] or "-"
                print(
                    "      {0:<40} {1:<12} {2:<10} <- {3}".format(
                        name, answer, member["support"], provider
                    ),
                    file=out,
                )
    for group in section["missing_groups"]:
        print("not supported by this backend: group {0}".format(group), file=out)
    if verbose and section["differences"]:
        print("differences from the shared vocabulary:", file=out)
        for group, members in sorted(section["differences"].items()):
            print("  {0} ({1})".format(group, len(members)), file=out)
            if verbose >= 2:
                for member in members:
                    print("      {0}".format(member), file=out)


def _print_protocols(section: Dict[str, Any], verbose: int, out: TextIO) -> None:
    if not section["families"]:
        print("not supported by this backend: no protocol families declared", file=out)
    for family, protocols in section["families"].items():
        print("{0}:".format(family), file=out)
        for protocol_name, entry in protocols.items():
            print(
                "  {0:<42} {1}/{2} {3:>5.1f}%  [{4}]".format(
                    protocol_name,
                    entry["supported"],
                    entry["total"],
                    entry["percentage"],
                    entry["origin"],
                ),
                file=out,
            )
            if verbose:
                for method, value in entry.get("methods", {}).items():
                    origin = entry.get("method_origins", {}).get(method)
                    suffix = "  [{0}]".format(origin) if origin else ""
                    print("      {0}: {1}{2}".format(method, value, suffix), file=out)
    for family in section["missing_families"]:
        print("not supported by this backend: family {0}".format(family), file=out)


def _print_suggestions(section: Dict[str, Any], out: TextIO) -> None:
    families = section.get("families") or {}
    counts = section.get("counts") or {}
    if not families:
        print("not supported by this backend: no suggestion protocols are exported", file=out)
        return
    for category, entries in families.items():
        tally = counts.get(category) or {}
        supported = tally.get("supported", sum(1 for entry in entries if entry["supported"]))
        total = tally.get("total", len(entries))
        note = "" if supported else " -- none supported"
        print(
            "{0} ({1}/{2} supported{3}):".format(category, supported, total, note),
            file=out,
        )
        for entry in entries:
            marker = "supported" if entry["supported"] else "unsupported"
            print(
                "  {0:<44} {1:<14} {2}".format(
                    entry["protocol"], "[{0}]".format(marker), entry["explanation"]
                ),
                file=out,
            )


def _print_sections(payload: Dict[str, Any], args: argparse.Namespace, out: TextIO) -> None:
    verbose = args.verbose
    for section, value in payload.items():
        if section == SECTION_VERSION:
            _print_version(value, out)
        elif section == SECTION_CONNECTION:
            _print_connection(value, out)
        elif section == SECTION_CAPABILITIES:
            _print_capabilities(value, verbose, out)
        elif section == SECTION_PROTOCOLS:
            _print_protocols(value, verbose, out)
        elif section == SECTION_PARTITION:
            _print_partition_status(value, out)
        elif section == SECTION_SUGGESTIONS:
            _print_suggestions(value, out)


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def run(
    args: argparse.Namespace, adapter: InfoCliAdapter, out: Optional[TextIO] = None
) -> int:
    """Handle one ``info`` invocation and return its exit code."""
    if out is None:
        out = sys.stdout
    backend = adapter.open_backend(args)
    try:
        try:
            backend.introspect_and_adapt()
        except Exception:  # noqa: BLE001 -- an unadapted dialect still answers
            pass
        dialect = backend.dialect
        live = _live_version(backend)
        unknown = [
            section
            for section in args.sections
            if section not in SECTION_CHOICES
        ]
        if unknown:
            # Validated here rather than with argparse's ``choices``: on
            # Python 3.9 an empty ``nargs='*'`` positional is itself checked
            # against ``choices`` and rejected as ``invalid choice: []``.
            print(
                "unknown section(s): "
                + ", ".join(unknown)
                + "; choose from "
                + ", ".join(SECTION_CHOICES),
                file=out,
            )
            # Same contract argparse gave before choices were removed: an
            # unknown section is a usage error with exit code 2.
            raise SystemExit(EXIT_USAGE)
        sections = requested_sections(args)

        if not sections:
            card = _card_payload(
                dialect,
                _version_payload(args, dialect, live),
                _connection_payload(backend),
                describe_dialect(dialect),
                _partition_status_payload(dialect),
                adapter,
            )
            if args.format == "json":
                print(json.dumps(card, indent=2, default=str), file=out)
            else:
                _print_card(card, out)
            return EXIT_ACTION

        payload = _build_sections(args, adapter, backend, dialect, live, sections)
        if args.format == "json":
            print(json.dumps(payload, indent=2, default=str), file=out)
        else:
            _print_sections(payload, args, out)
        return EXIT_ACTION
    finally:
        backend.disconnect()


__all__ = [
    "ALL_SECTIONS",
    "EXIT_ACTION",
    "InfoCliAdapter",
    "SECTION_CAPABILITIES",
    "SECTION_CHOICES",
    "SECTION_CONNECTION",
    "SECTION_PARTITION",
    "SECTION_PROTOCOLS",
    "SECTION_SUGGESTIONS",
    "SECTION_VERSION",
    "SECTIONS",
    "SUGGESTION_CATEGORY_ORDER",
    "group_suggestion_protocols",
    "register",
    "requested_sections",
    "run",
    "suggestion_category",
]
