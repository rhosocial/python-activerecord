# src/rhosocial/activerecord/backend/cli/partition.py
"""Shared implementation of the backend CLIs' ``partition`` command.

Every backend CLI offers the same four verbs and flags, but the answers come
from that backend's own dialect: a capability probe says whether the engine has
a direct statement, and the suggestion protocol says what can be done for the
intent. This module owns the vocabulary, request construction, formatting and
exit codes; a backend supplies a :class:`PartitionCliAdapter` with its
connection arguments, backend factory, table resolver and expression factories.

Nothing here assembles SQL: a valued answer carries expression nodes, and
``apply`` executes them through the backend's own ``execute``. Backends extend
the group with their own verbs through ``register(..., extra=...)``, so a
vendor-only capability stays visible instead of being forced into the shared
vocabulary.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from typing import Any, Dict, Optional, Protocol, TextIO

from ..expression.column_types import Column
from ..expression.objects import Table
from ..suggestion import (
    PartitionAddRequest,
    PartitionAnalyzeRequest,
    PartitionAttachRequest,
    PartitionBuildRequest,
    PartitionCheckRequest,
    PartitionCoalesceRequest,
    PartitionDetachRequest,
    PartitionDropRequest,
    PartitionExchangeRequest,
    PartitionMergeRequest,
    PartitionMoveRequest,
    PartitionOperation,
    PartitionOptimizeRequest,
    PartitionProperty,
    PartitionRebuildRequest,
    PartitionRemovePartitioningRequest,
    PartitionRepairRequest,
    PartitionRetentionRequest,
    PartitionSplitRequest,
    PartitionStrategy,
    PartitionSubAddRequest,
    PartitionSubCoalesceRequest,
    PartitionSubDropRequest,
    PartitionSubExchangeRequest,
    PartitionSubMergeRequest,
    PartitionSubMoveRequest,
    PartitionSubSplitRequest,
    PartitionTableDropRequest,
    PartitionTruncateRequest,
    SuggestionValueState,
)
from ..suggestion import protocols as suggestion_protocols
from ..suggestion import resolve_partition_suggestion
from ..suggestion.definitions import PartitionMoveTarget, PartitionSubpartition

#: Exit codes shared by every backend CLI.
EXIT_ACTION = 0
EXIT_REFUSED = 1
EXIT_NO_ACTION = 2
EXIT_ABSENT = 3
EXIT_USAGE = 4
EXIT_EXECUTION = 5

#: operation -> the capability probe that answers whether the engine has the
#: direct statement. ``retention`` and ``table_drop`` have no probe of
#: their own: the CREATE-time clause is no statement of its own, retention is
#: derived from RANGE plus drop, and table_drop is the ordinary table lifecycle.
OPERATION_PROBES = {
    "add": "supports_add_partition",
    "drop": "supports_drop_partition",
    "truncate": "supports_truncate_partition",
    "detach": "supports_detach_partition",
    "attach": "supports_attach_partition",
    "exchange": "supports_exchange_partition",
    "split": "supports_split_partition",
    "merge": "supports_merge_partition",
    "coalesce": "supports_coalesce_partition",
    "remove_partitioning": "supports_remove_partitioning",
    "move": "supports_move_partition",
    "analyze": "supports_analyze_partition",
    "check": "supports_check_partition",
    "optimize": "supports_optimize_partition",
    "rebuild": "supports_rebuild_partition",
    "repair": "supports_repair_partition",
    "sub_add": "supports_add_subpartition",
    "sub_drop": "supports_drop_subpartition",
    "sub_split": "supports_split_subpartition",
    "sub_merge": "supports_merge_subpartition",
    "sub_move": "supports_move_subpartition",
    "sub_exchange": "supports_exchange_subpartition",
    "sub_coalesce": "supports_coalesce_subpartition",
}

#: operation -> the request class that declares exactly that operation's fields.
REQUEST_CLASSES: Dict[PartitionOperation, type] = {
    PartitionOperation.BUILD: PartitionBuildRequest,
    PartitionOperation.ADD: PartitionAddRequest,
    PartitionOperation.DROP: PartitionDropRequest,
    PartitionOperation.TRUNCATE: PartitionTruncateRequest,
    PartitionOperation.DETACH: PartitionDetachRequest,
    PartitionOperation.ATTACH: PartitionAttachRequest,
    PartitionOperation.EXCHANGE: PartitionExchangeRequest,
    PartitionOperation.SPLIT: PartitionSplitRequest,
    PartitionOperation.MERGE: PartitionMergeRequest,
    PartitionOperation.COALESCE: PartitionCoalesceRequest,
    PartitionOperation.REMOVE_PARTITIONING: PartitionRemovePartitioningRequest,
    PartitionOperation.MOVE: PartitionMoveRequest,
    PartitionOperation.ANALYZE: PartitionAnalyzeRequest,
    PartitionOperation.CHECK: PartitionCheckRequest,
    PartitionOperation.OPTIMIZE: PartitionOptimizeRequest,
    PartitionOperation.REBUILD: PartitionRebuildRequest,
    PartitionOperation.REPAIR: PartitionRepairRequest,
    PartitionOperation.RETENTION: PartitionRetentionRequest,
    PartitionOperation.TABLE_DROP: PartitionTableDropRequest,
    PartitionOperation.SUB_ADD: PartitionSubAddRequest,
    PartitionOperation.SUB_DROP: PartitionSubDropRequest,
    PartitionOperation.SUB_SPLIT: PartitionSubSplitRequest,
    PartitionOperation.SUB_MERGE: PartitionSubMergeRequest,
    PartitionOperation.SUB_MOVE: PartitionSubMoveRequest,
    PartitionOperation.SUB_EXCHANGE: PartitionSubExchangeRequest,
    PartitionOperation.SUB_COALESCE: PartitionSubCoalesceRequest,
}


class PartitionCliAdapter(Protocol):
    """What one backend CLI supplies to the shared partition command.

    ``make_definition`` is deliberately context-free: ``NAME=VALUE`` is a
    backend-defined grammar, and a backend whose boundary shape depends on the
    strategy encodes that in the text itself (for example ``LT:``/``IN:``
    prefixes). ``state_schema`` is optional: a backend whose only namespace is
    the database can map a ``Table``'s catalog slot to the introspector's schema
    argument.
    """

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add the backend's connection flags to *parser*."""

    def open_backend(self, args: argparse.Namespace) -> Any:
        """Return a connected backend for *args* (the caller disconnects it)."""

    def resolve_table(self, backend: Any, args: argparse.Namespace) -> Any:
        """Return the expression ``Table`` the command acts on."""

    def make_definition(self, dialect: Any, text: str) -> Any:
        """Turn a backend-defined definition text into a partition definition."""

    def make_subpartition(self, dialect: Any, text: str) -> Optional[PartitionSubpartition]:
        """Turn ``STRATEGY:KEYS:COUNT`` into a ``PartitionSubpartition``."""


def run_or_exit(
    args: argparse.Namespace,
    adapter: PartitionCliAdapter,
    out: Optional[TextIO] = None,
) -> None:
    """Run one command and translate its exit code into ``SystemExit``.

    Backend ``__main__`` modules ignore a handler's return value, so an adapter
    that wants a non-zero code to reach the shell calls this instead of
    ``run``.
    """
    code = run(args, adapter, out=out)
    if code:
        raise SystemExit(code)


def _protocol(operation: PartitionOperation) -> Any:
    suffix = "".join(part.capitalize() for part in operation.value.split("_"))
    return getattr(suggestion_protocols, f"Partition{suffix}SuggestionSupport")


def _probe(dialect: Any, operation: PartitionOperation) -> Optional[bool]:
    name = OPERATION_PROBES.get(operation.value)
    if name is None:
        return None
    probe = getattr(dialect, name, None)
    return bool(probe()) if probe is not None else False


def _table_label(table: Any) -> str:
    parts = [
        getattr(table, "catalog_name", None),
        getattr(table, "schema_name", None),
        getattr(table, "name", None),
    ]
    return ".".join(str(part) for part in parts if part)


def _state_schema(adapter: PartitionCliAdapter, table: Any) -> Optional[str]:
    hook = getattr(adapter, "state_schema", None)
    if hook is not None:
        return hook(table)
    return getattr(table, "schema_name", None)


def _read_state(
    adapter: PartitionCliAdapter,
    backend: Any,
    table: Any,
    include_stats: bool = False,
) -> Any:
    """The live partition state, or ``None`` when the backend cannot read it."""
    try:
        backend.introspector.clear_cache()
        kwargs = {"schema": _state_schema(adapter, table)}
        if include_stats:
            kwargs["include_stats"] = True
        return backend.introspector.get_partition_state(getattr(table, "name", table), **kwargs)
    except Exception:  # noqa: BLE001 -- a missing table or no metadata support
        return None


def _strategy(args: argparse.Namespace, state: Any) -> Optional[PartitionStrategy]:
    if args.strategy:
        return PartitionStrategy(args.strategy)
    scheme = getattr(state, "scheme", None)
    if scheme is not None:
        word = str(getattr(scheme, "value", scheme)).upper()
        try:
            return PartitionStrategy(word)
        except ValueError:
            return None
    return None


def _request(
    args: argparse.Namespace, adapter: PartitionCliAdapter, dialect: Any, state: Any
) -> Any:
    strategy = _strategy(args, state)
    if strategy is None:
        if args.op == "table_drop":
            # Dropping the whole table reads no strategy, but the request
            # still requires a value; RANGE is the neutral one.
            strategy = PartitionStrategy.RANGE
        else:
            return None
    table = args._table
    make_plan = getattr(adapter, "make_plan", None)
    if args.plan_field and make_plan is not None:
        # Some backends carry a layout (function, scheme, boundaries) that a
        # Table reference cannot express; the adapter owns that grammar.
        table = make_plan(dialect, args.plan_field)
    target = tuple(adapter.make_definition(dialect, item) for item in args.target)
    if getattr(args, "target_table", None):
        # exchange/attach/detach name a standalone table, not a boundary.
        target = (
            Table(
                dialect,
                args.target_table,
                schema_name=args.schema,
                catalog_name=args.catalog,
            ),
        )
    operation = PartitionOperation(args.op)
    values = {
        "table": table,
        "names": tuple(args.name),
        "source": args.source,
        "target": target,
        "definitions": tuple(adapter.make_definition(dialect, item) for item in args.definition),
        "keys": tuple(Column(dialect, key) for key in args.key),
        "count": args.count,
        "interval": args.interval,
        "subpartition": (
            adapter.make_subpartition(dialect, args.subpartition) if args.subpartition else None
        ),
        "cluster_keys": tuple(args.cluster_key),
        "cutoff": args.cutoff,
        "destination": args.destination,
        "destination_kind": (
            PartitionMoveTarget(args.destination_kind) if args.destination_kind else None
        ),
        "validation": args.validation,
        "including_indexes": args.including_indexes,
        "concurrently": args.concurrently,
        "finalize": args.finalize,
    }
    request_class = REQUEST_CLASSES[operation]
    accepted = {field.name for field in dataclasses.fields(request_class)}
    return request_class(
        strategy=strategy,
        requested=tuple(PartitionProperty(item) for item in args.requested),
        **{name: value for name, value in values.items() if name in accepted},
    )


def _add_table_args(parser: argparse.ArgumentParser, *, required: bool = True) -> None:
    parser.add_argument("--table", required=required, help="Table name, optionally qualified")
    parser.add_argument("--schema", default=None, help="Schema override")
    parser.add_argument("--catalog", default=None, help="Catalog override")


def _add_request_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--op", required=True, choices=[op.value for op in PartitionOperation])
    parser.add_argument("--strategy", choices=[item.value for item in PartitionStrategy])
    parser.add_argument("--name", action="append", default=[], help="Partition name/id")
    parser.add_argument("--source", default=None)
    parser.add_argument("--target", action="append", default=[], help="Backend-defined text")
    parser.add_argument(
        "--target-table",
        default=None,
        help="Standalone table for exchange/attach/detach",
    )
    parser.add_argument("--definition", action="append", default=[], help="Backend-defined text")
    parser.add_argument("--key", action="append", default=[], help="Partition key column")
    parser.add_argument("--count", type=int, default=None)
    parser.add_argument("--cutoff", default=None)
    parser.add_argument("--destination", default=None)
    parser.add_argument("--destination-kind", choices=[item.value for item in PartitionMoveTarget])
    parser.add_argument("--validation", dest="validation", action="store_true", default=None)
    parser.add_argument("--no-validation", dest="validation", action="store_false")
    parser.add_argument("--including-indexes", action="store_true", default=None)
    parser.add_argument("--concurrently", action="store_true")
    parser.add_argument("--finalize", action="store_true")
    parser.add_argument("--interval", default=None)
    parser.add_argument("--cluster-key", action="append", default=[])
    parser.add_argument("--subpartition", default=None, help="STRATEGY:KEYS:COUNT")
    parser.add_argument("--requested", action="append", default=[], help="Reported property")
    parser.add_argument(
        "--plan-field",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help=(
            "Opaque plan field for backends whose layout is not a Table "
            "(the adapter decides the grammar)"
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        "--format",
        dest="format",
        choices=("table", "json"),
        default="table",
        help="Output format",
    )


def register(
    subparsers: Any,
    adapter: PartitionCliAdapter,
    *,
    extra: Optional[Any] = None,
) -> argparse.ArgumentParser:
    """Register the ``partition`` group and return its parser.

    ``extra`` is a callable ``(verbs, adapter) -> None`` through which a backend
    adds its own verbs under the same group; that is how a vendor-only
    capability stays visible instead of being forced into the shared
    vocabulary.
    """
    group = subparsers.add_parser(
        "partition",
        help="Partition maintenance",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""A backend may have no direct statement for an operation yet still
answer with an equivalent mechanism (for example a RANGE split expressed as
REORGANIZE). plan/apply mark that case explicitly; --op names the intent, not
the SQL verb.""",
    )
    verbs = group.add_subparsers(dest="partition_command", required=True)

    status = verbs.add_parser("status", help="Show the partition capability matrix")
    _add_table_args(status, required=False)
    _add_output_arg(status)
    adapter.add_connection_args(status)

    listing = verbs.add_parser("list", help="List a table's live partitions")
    _add_table_args(listing)
    listing.add_argument("--stats", action="store_true", help="Include row/size estimates")
    _add_output_arg(listing)
    adapter.add_connection_args(listing)

    for verb, help_text in (
        ("plan", "Show the suggestion for one operation (no DDL)"),
        ("apply", "Run the suggestion's chain after confirmation"),
    ):
        parser = verbs.add_parser(verb, help=help_text)
        _add_table_args(parser)
        _add_request_args(parser)
        if verb == "apply":
            parser.add_argument("--yes", action="store_true", help="Confirm execution")
        adapter.add_connection_args(parser)

    if extra is not None:
        extra(verbs, adapter)
    return group


def _add_output_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o",
        "--output",
        "--format",
        dest="format",
        choices=("table", "json"),
        default="table",
        help="Output format",
    )


def _status_payload(dialect: Any) -> dict:
    rows = []
    for operation in PartitionOperation:
        rows.append(
            {
                "operation": operation.value,
                "probe": OPERATION_PROBES.get(operation.value),
                "probe_value": _probe(dialect, operation),
                "implemented": isinstance(dialect, _protocol(operation)),
            }
        )
    return {"dialect": dialect.name, "operations": rows}


def _print_status(payload: dict, out: TextIO) -> None:
    print(f"dialect: {payload['dialect']}", file=out)
    print(f"{'operation':22} {'probe':38} {'value':6} protocol", file=out)
    for row in payload["operations"]:
        value = "-" if row["probe_value"] is None else str(row["probe_value"])
        probe = row["probe"] or "-"
        protocol = "implemented" if row["implemented"] else "absent"
        print(f"{row['operation']:22} {probe:38} {value:6} {protocol}", file=out)


def _list_payload(table: Any, state: Any) -> Optional[dict]:
    if state is None:
        return None
    return {
        "table": _table_label(table),
        "scheme": getattr(getattr(state, "scheme", None), "value", None),
        "key_columns": list(getattr(state, "key_columns", ())),
        "partitions": [
            {
                "name": bound.name,
                "lower": bound.lower,
                "upper": bound.upper,
                "values": list(bound.values),
                "row_count": bound.row_count,
                "size_bytes": bound.size_bytes,
            }
            for bound in state.bounds
        ],
    }


def _rich_console(out: TextIO) -> Any:
    """A rich console on *out*, or ``None`` when rich is not installed."""
    try:
        from rich.console import Console
    except ImportError:
        return None
    return Console(file=out)


def _print_list(payload: dict, out: TextIO) -> None:
    console = _rich_console(out)
    if console is not None:
        from ..output_rich import RichOutputProvider

        records = [
            {
                **item,
                "partition_method": payload["scheme"],
                "partition_expression": ", ".join(payload["key_columns"]),
            }
            for item in payload["partitions"]
        ]
        provider = RichOutputProvider(console=console)
        provider.display_partitions(records, title=f"Partitions of {payload['table']}")
        return
    print(f"table: {payload['table']}", file=out)
    print(f"scheme: {payload['scheme']}  keys: {', '.join(payload['key_columns'])}", file=out)
    if not payload["partitions"]:
        print("partitions: <none>", file=out)
    for item in payload["partitions"]:
        bounds = item["upper"] or (item["values"] and ", ".join(item["values"])) or ""
        stats = (
            f"  rows={item['row_count']} size={item['size_bytes']}"
            if item["row_count"] is not None or item["size_bytes"] is not None
            else ""
        )
        print(f"  {item['name']:24} < {bounds}{stats}", file=out)


def _answer_payload(operation: PartitionOperation, table: Any, answer: Any, dialect: Any) -> dict:
    sql = []
    for expression in answer.operations:
        text, params = expression.to_sql()
        sql.append({"sql": text, "params": list(params)})
    probe_value = _probe(dialect, operation)
    equivalent = probe_value is False and answer.state is SuggestionValueState.VALUED
    return {
        "operation": operation.value,
        "table": _table_label(table),
        "implemented": True,
        "status": answer.status.value,
        "state": answer.state.value,
        # ``direct_support`` is None when the operation has no probe of its
        # own (the CREATE-time clause, retention, table_drop); otherwise it repeats the engine
        # fact. An answer can be valued through an equivalent mechanism even
        # when the direct statement does not exist, and that is stated.
        "direct_support": probe_value,
        "equivalent_support": equivalent,
        "sql": sql,
        "alternatives": [item.value for item in answer.alternatives],
        "reason": getattr(answer, "reason", ""),
        "property_reports": [
            {"name": report.name.value, "honoured": report.honoured, "reason": report.reason}
            for report in answer.property_reports
        ],
    }


def _print_answer(payload: dict, out: TextIO) -> None:
    print(f"{payload['operation']}: {payload['status']} / {payload['state']}", file=out)
    if payload.get("equivalent_support"):
        print(
            "  note: this backend has no direct statement for the operation; "
            "the chain uses an equivalent mechanism",
            file=out,
        )
    for statement in payload["sql"]:
        print(f"  SQL: {statement['sql']}", file=out)
        if statement["params"]:
            print(f"  params: {tuple(statement['params'])}", file=out)
    if payload["alternatives"]:
        print("  alternatives: " + ", ".join(payload["alternatives"]), file=out)
    if payload.get("reason"):
        print(f"  reason: {payload['reason']}", file=out)
    for report in payload["property_reports"]:
        mark = "honoured" if report["honoured"] else "refused"
        reason = f" -- {report['reason']}" if report["reason"] else ""
        print(f"  property {report['name']}: {mark}{reason}", file=out)


def _exit_code(status: str, state: str) -> int:
    if state == SuggestionValueState.VALUED.value:
        return EXIT_ACTION
    if status == "refused":
        return EXIT_REFUSED
    return EXIT_NO_ACTION


def run(
    args: argparse.Namespace, adapter: PartitionCliAdapter, out: Optional[TextIO] = None
) -> int:
    """Handle one ``partition`` invocation and return its exit code."""
    if out is None:
        out = sys.stdout
    backend = adapter.open_backend(args)
    try:
        dialect = backend.dialect
        try:
            backend.introspect_and_adapt()
            dialect = backend.dialect
        except Exception:  # noqa: BLE001 -- an unadapted dialect still answers
            pass

        if args.partition_command == "status":
            payload = _status_payload(dialect)
            if args.table:
                table = adapter.resolve_table(backend, args)
                listing = _list_payload(table, _read_state(adapter, backend, table))
                if args.format == "json":
                    payload["table"] = listing
                    print(json.dumps(payload, indent=2), file=out)
                    return EXIT_ACTION
                _print_status(payload, out)
                return _print_or_absent(listing, out)
            if args.format == "json":
                print(json.dumps(payload, indent=2), file=out)
            else:
                _print_status(payload, out)
            return EXIT_ACTION

        table = adapter.resolve_table(backend, args)
        args._table = table
        state = _read_state(adapter, backend, table, include_stats=getattr(args, "stats", False))

        if args.partition_command == "list":
            if not dialect.supports_partition_metadata_introspection():
                print(f"{dialect.name} cannot read partition metadata", file=out)
                return EXIT_NO_ACTION
            listing = _list_payload(table, state)
            if args.format == "json":
                print(json.dumps(listing, indent=2), file=out)
                return EXIT_ACTION if listing is not None else EXIT_NO_ACTION
            return _print_or_absent(listing, out)

        request = _request(args, adapter, dialect, state)
        if request is None:
            print(
                "no partition strategy: pass --strategy or target a partitioned table",
                file=out,
            )
            return EXIT_USAGE
        resolution = resolve_partition_suggestion(dialect, request)
        if not resolution.implemented:
            if args.format == "json":
                print(
                    json.dumps(
                        {
                            "operation": request.operation.value,
                            "table": _table_label(table),
                            "implemented": False,
                        },
                        indent=2,
                    ),
                    file=out,
                )
            else:
                print(f"{request.operation.value}: structurally absent", file=out)
                print(
                    "  this backend does not implement the operation's protocol",
                    file=out,
                )
            return EXIT_ABSENT

        payload = _answer_payload(request.operation, table, resolution.answer, dialect)
        state_word = payload["state"]
        code = _exit_code(payload["status"], state_word)

        if args.partition_command == "apply" and state_word == SuggestionValueState.VALUED.value:
            if not args.yes:
                payload["applied"] = False
                payload["note"] = "pass --yes to execute the chain"
                code = EXIT_USAGE
            else:
                before = [bound.name for bound in (state.bounds if state is not None else ())]
                try:
                    for expression in resolution.answer.operations:
                        backend.execute(*expression.to_sql())
                except Exception as error:  # noqa: BLE001 -- reported, not hidden
                    payload["applied"] = False
                    payload["error"] = str(error)
                    if args.format == "json":
                        print(json.dumps(payload, indent=2), file=out)
                    else:
                        _print_answer(payload, out)
                        print(f"execution failed: {error}", file=out)
                    return EXIT_EXECUTION
                after_state = _read_state(adapter, backend, table)
                after = [
                    bound.name for bound in (after_state.bounds if after_state is not None else ())
                ]
                payload["applied"] = True
                payload["partitions_before"] = before
                payload["partitions_after"] = after

        if args.format == "json":
            print(json.dumps(payload, indent=2), file=out)
        else:
            _print_answer(payload, out)
            if "applied" in payload:
                if payload["applied"]:
                    print(
                        "applied: partitions "
                        f"before={payload['partitions_before']} "
                        f"after={payload['partitions_after']}",
                        file=out,
                    )
                elif payload.get("note"):
                    print(f"not applied: {payload['note']}", file=out)
        return code
    finally:
        backend.disconnect()


def _print_or_absent(listing: Optional[dict], out: TextIO) -> int:
    if listing is None:
        print("cannot read partition metadata for this table", file=out)
        return EXIT_NO_ACTION
    _print_list(listing, out)
    return EXIT_ACTION


__all__ = [
    "EXIT_ABSENT",
    "EXIT_ACTION",
    "EXIT_EXECUTION",
    "EXIT_NO_ACTION",
    "EXIT_REFUSED",
    "EXIT_USAGE",
    "OPERATION_PROBES",
    "PartitionCliAdapter",
    "register",
    "run",
    "run_or_exit",
]
