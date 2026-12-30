# src/rhosocial/activerecord/backend/impl/sqlite/cli/info.py
"""SQLite's adapter for the shared backend ``info`` command.

The vocabulary, section selection, formatting and exit codes live in
:mod:`rhosocial.activerecord.backend.cli.info`; this module supplies SQLite's
answers: connection flags from :mod:`.connection`, a ``SQLiteBackend`` factory
(defaulting to an in-memory database), the capability protocol families this
backend displays, and SQLite's own protocols. SQLite's own protocols are not
listed in the family table: the shared command appends them under
``SQLite-specific``.
"""

from __future__ import annotations

import argparse
from typing import Any, Dict, List

from rhosocial.activerecord.backend.cli import info as info_cli
from rhosocial.activerecord.backend.dialect.protocols import (
    AdvancedGroupingSupport,
    ArraySupport,
    CreateSchemaSupport,
    CTESupport,
    DataProfileIntrospectionSupport,
    DdlExtractionIntrospectionSupport,
    ExplainSupport,
    FilterClauseSupport,
    GeneratedColumnSupport,
    GraphSupport,
    ILIKESupport,
    IndexObjectSupport,
    JoinSupport,
    JSONSupport,
    LateralJoinSupport,
    LockingSupport,
    MergeSupport,
    OperationalStatsIntrospectionSupport,
    OrderedSetAggregationSupport,
    QualifyClauseSupport,
    ReturningSupport,
    RoutineObjectSupport,
    SequenceObjectSupport,
    SetOperationSupport,
    StructureIntrospectionSupport,
    TableObjectSupport,
    TemporalTableSupport,
    TriggerObjectSupport,
    TruncateSupport,
    UpsertSupport,
    ViewObjectSupport,
    WindowFunctionSupport,
)
from rhosocial.activerecord.backend.impl.sqlite.protocols import (
    SQLiteExtensionSupport,
    SQLitePragmaSupport,
)

from .connection import add_connection_args, create_backend

#: Protocol family groups for display. SQLite's own protocols are not listed
#: here: they go through :meth:`SQLiteInfoCliAdapter.vendor_protocols` and the
#: shared command prints them under ``SQLite-specific``.
PROTOCOL_FAMILY_GROUPS: Dict[str, List[type]] = {
    "Query Features": [
        WindowFunctionSupport,
        CTESupport,
        FilterClauseSupport,
        SetOperationSupport,
        AdvancedGroupingSupport,
    ],
    "JOIN Support": [JoinSupport, LateralJoinSupport],
    "Data Types": [JSONSupport, ArraySupport],
    "DML Features": [
        ReturningSupport,
        UpsertSupport,
        MergeSupport,
        OrderedSetAggregationSupport,
    ],
    "Transaction & Locking": [LockingSupport, TemporalTableSupport],
    "Query Analysis": [ExplainSupport, GraphSupport, QualifyClauseSupport],
    "DDL - Table": [TableObjectSupport, TruncateSupport, GeneratedColumnSupport],
    "DDL - View": [ViewObjectSupport],
    "DDL - Schema & Index": [CreateSchemaSupport, IndexObjectSupport],
    "DDL - Sequence & Trigger": [
        SequenceObjectSupport,
        TriggerObjectSupport,
        RoutineObjectSupport,
    ],
    "String Matching": [ILIKESupport],
    # The four introspection families print like any other family, including
    # the ones SQLite answers all-False: 0% is the honest report, and hiding
    # the row would make "not measured" look like "not asked".
    "Structure Introspection": [StructureIntrospectionSupport],
    "Operational Stats": [OperationalStatsIntrospectionSupport],
    "Data Profile": [DataProfileIntrospectionSupport],
    "DDL Extraction": [DdlExtractionIntrospectionSupport],
}

#: SQLite's own capability protocols, printed as the ``SQLite-specific`` family.
VENDOR_PROTOCOLS: List[type] = [SQLiteExtensionSupport, SQLitePragmaSupport]


class SQLiteInfoCliAdapter:
    """What the shared info command needs from the SQLite backend."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add SQLite connection flags to *parser*."""
        add_connection_args(parser)

    def open_backend(self, args: argparse.Namespace) -> Any:
        """Return a connected backend for *args*.

        With no ``--db-file`` or named connection this is an in-memory
        database, which is all the report needs.
        """
        return create_backend(args)

    def protocol_families(self) -> Dict[str, List[type]]:
        return PROTOCOL_FAMILY_GROUPS

    def vendor_protocols(self) -> List[type]:
        return list(VENDOR_PROTOCOLS)

    def version_arg(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--version",
            type=str,
            default=None,
            help='SQLite version to simulate (e.g., "3.45.0"). '
            "Default: the live engine version.",
        )


ADAPTER = SQLiteInfoCliAdapter()


def create_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register the ``info`` command."""
    return info_cli.register(subparsers, ADAPTER)


def handle(args: argparse.Namespace) -> int:
    """Handle one ``info`` invocation."""
    return info_cli.run(args, ADAPTER)


__all__ = [
    "ADAPTER",
    "PROTOCOL_FAMILY_GROUPS",
    "SQLiteInfoCliAdapter",
    "VENDOR_PROTOCOLS",
    "create_parser",
    "handle",
]
