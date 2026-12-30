# src/rhosocial/activerecord/backend/cli/explain.py
"""Shared implementation of the backend CLIs' ``explain`` command.

Every backend CLI offers the same command and flags, while the SQL spelling,
supported options and plan format come from that backend's dialect. This module
owns the vocabulary, input handling, explainability validation, formatting and
exit codes; a backend supplies an :class:`ExplainCliAdapter` with its
connection arguments and backend factories.

A named query is resolved to an expression, and a raw SQL string is wrapped in
``RawSQL``; the dialect then formats the same ``ExplainStatement`` for both.
The generated statement runs through the backend's ordinary execution path, so
each engine returns its plan rows in its own shape. A target that is already an
EXPLAIN statement is refused rather than explained twice.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
from typing import Any, Dict, Optional, Protocol, TextIO

from ..errors import DatabaseError
from ..expression import (
    Executable,
    ExplainFormat,
    ExplainOptions,
    ExplainStatement,
    RawSQL,
)
from ..named_expression.exceptions import NamedExpressionError
from ..named_expression.resolver import resolve_named_expression
from ..options import ExecutionOptions
from ..schema import StatementType

#: Shared exit codes, matching the backend CLI convention.
EXIT_ACTION = 0
EXIT_REFUSED = 1
EXIT_USAGE = 4
EXIT_EXECUTION = 5

#: Statement types a named query may explain. DDL and transaction/COPY
#: statements are refused here; a backend that grows a server-side exception
#: can override through its adapter.
EXPLAINABLE_STATEMENTS = {
    StatementType.DQL,
    StatementType.SELECT,
    StatementType.DML,
}

_OUTPUT_CHOICES = ("table", "json", "csv", "tsv")

_LEADING_SQL_NOISE = re.compile(r"^(?:\s*(?:--[^\n]*\n|/\*.*?\*/))*\s*", re.DOTALL)
_EXPLAIN_PREFIX = re.compile(r"EXPLAIN\b", re.IGNORECASE)
_DML_PREFIX = re.compile(r"(?:INSERT|UPDATE|DELETE|MERGE)\b", re.IGNORECASE)
_DML_ANYWHERE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|MERGE)\b", re.IGNORECASE)
_WITH_PREFIX = re.compile(r"WITH\b", re.IGNORECASE)

_DOLLAR_TAG = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$")


def _mask_sql_noise(sql: str) -> str:
    """Blank quoted literals and comments, preserving offsets for a keyword scan.

    Only a WITH-prefixed statement is scanned this way: a data-modifying CTE
    must not slip past the ANALYZE/--force guard just because it starts with
    ``WITH``. Quoted text is blanked so a literal mentioning UPDATE/DELETE
    does not trigger the guard.
    """
    chars = list(sql)
    index = 0
    length = len(sql)

    def blank(start: int, end: int) -> None:
        for position in range(start, min(end, length)):
            chars[position] = " "

    while index < length:
        char = sql[index]
        if char in "'\"`":
            start = index
            index += 1
            while index < length:
                if sql[index] == char:
                    if index + 1 < length and sql[index + 1] == char:
                        index += 2
                        continue
                    index += 1
                    break
                index += 1
            blank(start, index)
            continue
        if char == "-" and sql.startswith("--", index):
            start = index
            newline = sql.find("\n", index)
            index = length if newline == -1 else newline
            blank(start, index)
            continue
        if char == "/" and sql.startswith("/*", index):
            start = index
            depth = 1
            index += 2
            while index < length and depth:
                if sql.startswith("/*", index):
                    depth += 1
                    index += 2
                elif sql.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            blank(start, index)
            continue
        if char == "$":
            tag = _DOLLAR_TAG.match(sql, index)
            if tag:
                start = index
                closer = tag.group(0)
                end = sql.find(closer, tag.end())
                index = length if end == -1 else end + len(closer)
                blank(start, index)
                continue
        index += 1
    return "".join(chars)


def _has_top_level_semicolon(sql: str) -> bool:
    """Whether *sql* has a ``;`` outside quotes and comments.

    A trailing separator is not a second statement: the caller strips it
    before asking. Everything else at top level means the input carries more
    than one statement, which this command refuses to run.
    """
    index = 0
    length = len(sql)
    while index < length:
        char = sql[index]
        if char == "'" or char == '"' or char == "`":
            index += 1
            while index < length:
                if sql[index] == char:
                    # A doubled quote is an escaped quote, not the end.
                    if index + 1 < length and sql[index + 1] == char:
                        index += 2
                        continue
                    index += 1
                    break
                index += 1
            continue
        if char == "-" and sql.startswith("--", index):
            newline = sql.find("\n", index)
            index = length if newline == -1 else newline + 1
            continue
        if char == "/" and sql.startswith("/*", index):
            depth = 1
            index += 2
            while index < length and depth:
                if sql.startswith("/*", index):
                    depth += 1
                    index += 2
                elif sql.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            continue
        if char == "$":
            tag = _DOLLAR_TAG.match(sql, index)
            if tag:
                closer = tag.group(0)
                end = sql.find(closer, tag.end())
                index = length if end == -1 else end + len(closer)
                continue
        if char == ";":
            return True
        index += 1
    return False


class ExplainUsageError(Exception):
    """The command line asks for something the explain contract forbids."""


class ExplainCliAdapter(Protocol):
    """What one backend CLI supplies to the shared explain command."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add the backend's connection flags to *parser*."""

    def open_sync_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected synchronous backend for *args*."""

    def open_async_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected asynchronous backend for *args*."""

    # A backend whose EXPLAIN is not one SQL statement may also implement
    # ``execute_sync(backend, expression, options)`` and its async twin.
    # The hook returns the backend's QueryResult; the default path formats
    # one ExplainStatement and executes it. Oracle uses this because
    # EXPLAIN PLAN FOR writes PLAN_TABLE and the plan needs a second read.
    #
    # A backend without an async implementation sets ``async_supported = False``
    # and may supply ``async_unavailable_message``. The command then refuses
    # ``--async`` with the refused exit code instead of trying to construct it.


class _Result:
    """The pieces of one explain run shared by sync and async paths."""

    def __init__(self, sql: str, rows: list, duration: float = 0.0):
        self.sql = sql
        self.rows = rows
        self.duration = duration


def _strip_sql_noise(sql: str) -> str:
    return _LEADING_SQL_NOISE.sub("", sql, count=1)


def _is_explain_sql(sql: str) -> bool:
    return bool(_EXPLAIN_PREFIX.match(_strip_sql_noise(sql)))


def _is_dml_sql(sql: str) -> bool:
    stripped = _strip_sql_noise(sql)
    if _DML_PREFIX.match(stripped):
        return True
    # A data-modifying CTE still executes DML; scan only the WITH form, with
    # quoted literals and comments blanked so text inside them does not count.
    if _WITH_PREFIX.match(stripped):
        return bool(_DML_ANYWHERE.search(_mask_sql_noise(stripped)))
    return False


def _provider(output_format: str, ascii_borders: bool):
    from ..output import CsvOutputProvider, JsonOutputProvider, TsvOutputProvider

    try:
        from ..output_rich import RichOutputProvider
    except ImportError:
        RichOutputProvider = None  # type: ignore[assignment]

    if output_format == "table" and RichOutputProvider is None:
        output_format = "json"
    if output_format == "table":
        from rich.console import Console

        return RichOutputProvider(console=Console(), ascii_borders=ascii_borders)
    if output_format == "json":
        return JsonOutputProvider()
    if output_format == "csv":
        return CsvOutputProvider()
    if output_format == "tsv":
        return TsvOutputProvider()
    raise ExplainUsageError("unsupported output format: %r" % output_format)


def _read_sql(args: argparse.Namespace) -> str:
    if args.named_query and (args.sql or args.file):
        raise ExplainUsageError("--named-query cannot be combined with a SQL argument or --file")
    if args.sql:
        source = args.sql
    elif args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as stream:
                source = stream.read()
        except FileNotFoundError:
            raise ExplainUsageError("file not found: %s" % args.file) from None
    elif not sys.stdin.isatty():
        try:
            source = sys.stdin.read()
        except (OSError, ValueError):
            source = ""
    else:
        source = ""
    if not source:
        raise ExplainUsageError("no SQL provided; pass a statement, --file, stdin or --named-query")
    if _has_top_level_semicolon(source.strip().rstrip(";")):
        raise ExplainUsageError("multiple SQL statements are not supported")
    if _is_explain_sql(source):
        raise ExplainUsageError("the SQL is already an EXPLAIN statement; pass the inner statement")
    return source


def _parse_params(values: list) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for value in values:
        if "=" not in value:
            raise ExplainUsageError("invalid --param %r; use KEY=VALUE" % value)
        key, raw = value.split("=", 1)
        try:
            result[key] = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            # Bare words (file names, SQL names, dates) stay strings.
            result[key] = raw
    return result


def _validate_named_expression(expression: Any) -> StatementType:
    if not isinstance(expression, Executable):
        raise ExplainUsageError(
            "named query returned %s, which is not an executable statement" % type(expression).__name__
        )
    statement_type = expression.statement_type
    if statement_type == StatementType.EXPLAIN:
        raise ExplainUsageError(
            "named query is already an EXPLAIN statement; use query to execute it or explain the inner statement"
        )
    if statement_type not in EXPLAINABLE_STATEMENTS:
        raise ExplainUsageError(
            "named query is %s, which is not explainable" % getattr(statement_type, "name", statement_type)
        )
    return statement_type


def _explain_options(dialect: Any, args: argparse.Namespace) -> ExplainOptions:
    plan_format = ExplainFormat(args.plan_format.upper()) if getattr(args, "plan_format", None) else None
    options = dict(
        analyze=args.analyze,
        verbose=args.verbose,
        costs=args.costs == "on",
        buffers=args.buffers,
        timing=args.timing,
        settings=args.settings,
        wal=args.wal,
        format=plan_format,
    )
    # The CLI stays human-readable by default. --suggested-format opts into
    # the dialect's machine-format answer; an explicit --plan-format still
    # wins because resolve() only fills an unnamed format.
    if args.suggested_format:
        return ExplainOptions.resolve(dialect, **options)
    return ExplainOptions(**options)


def _prepare(args: argparse.Namespace, dialect: Any) -> tuple:
    """Return ``(expression, statement_type, is_dml)`` for either input mode."""
    if args.named_query:
        if args.sql or args.file:
            raise ExplainUsageError("--named-query cannot be combined with a SQL argument or --file")
        params = _parse_params(args.params)
        expression = resolve_named_expression(args.named_query, dialect, params)
        statement_type = _validate_named_expression(expression)
        return expression, statement_type, statement_type == StatementType.DML

    sql = _read_sql(args)
    return RawSQL(dialect, sql), None, _is_dml_sql(sql)


def _require_force_for_dml(args: argparse.Namespace, is_dml: bool) -> None:
    if args.analyze and is_dml and not args.force:
        raise ExplainUsageError("EXPLAIN ANALYZE would execute a DML statement; pass --force to continue")


def _connect_sync(backend: Any) -> None:
    backend.connect()
    adapt = getattr(backend, "introspect_and_adapt", None)
    if callable(adapt):
        adapt()


async def _connect_async(backend: Any) -> None:
    await backend.connect()
    adapt = getattr(backend, "introspect_and_adapt", None)
    if callable(adapt):
        await backend.introspect_and_adapt()


def _disconnect_sync(backend: Any) -> None:
    if backend is not None and getattr(backend, "_connection", None):
        backend.disconnect()


async def _disconnect_async(backend: Any) -> None:
    if backend is not None and getattr(backend, "_connection", None):
        await backend.disconnect()


def _dry_run(expression: Any, options: ExplainOptions, dialect: Any) -> None:
    explain_expr = ExplainStatement(dialect, expression, options)
    sql, params = explain_expr.to_sql()
    print(sql)
    print("Params: %r" % (params,))


def _execute_sync(adapter: ExplainCliAdapter, backend: Any, expression: Any, options: ExplainOptions) -> Any:
    hook = getattr(adapter, "execute_sync", None)
    if hook is not None:
        return hook(backend, expression, options)
    explain_expr = ExplainStatement(backend.dialect, expression, options)
    sql, params = explain_expr.to_sql()
    return backend.execute(
        sql,
        params,
        options=ExecutionOptions(stmt_type=StatementType.EXPLAIN, process_result_set=True),
    )


async def _execute_async(adapter: ExplainCliAdapter, backend: Any, expression: Any, options: ExplainOptions) -> Any:
    hook = getattr(adapter, "execute_async", None)
    if hook is not None:
        return await hook(backend, expression, options)
    explain_expr = ExplainStatement(backend.dialect, expression, options)
    sql, params = explain_expr.to_sql()
    return await backend.execute(
        sql,
        params,
        options=ExecutionOptions(stmt_type=StatementType.EXPLAIN, process_result_set=True),
    )


def _run_sync(args: argparse.Namespace, adapter: ExplainCliAdapter) -> _Result:
    backend = adapter.open_sync_backend(args)
    try:
        _connect_sync(backend)
        expression, _, is_dml = _prepare(args, backend.dialect)
        _require_force_for_dml(args, is_dml)
        options = _explain_options(backend.dialect, args)
        if args.dry_run:
            _dry_run(expression, options, backend.dialect)
            return _Result("", [])
        result = _execute_sync(adapter, backend, expression, options)
        return _Result(getattr(result, "sql", ""), result.data or [], result.duration)
    finally:
        _disconnect_sync(backend)


async def _run_async(args: argparse.Namespace, adapter: ExplainCliAdapter) -> _Result:
    backend = adapter.open_async_backend(args)
    try:
        await _connect_async(backend)
        expression, _, is_dml = _prepare(args, backend.dialect)
        _require_force_for_dml(args, is_dml)
        options = _explain_options(backend.dialect, args)
        if args.dry_run:
            _dry_run(expression, options, backend.dialect)
            return _Result("", [])
        result = await _execute_async(adapter, backend, expression, options)
        return _Result(getattr(result, "sql", ""), result.data or [], result.duration)
    finally:
        await _disconnect_async(backend)


def _display(args: argparse.Namespace, result: _Result) -> None:
    if args.dry_run:
        return
    provider = _provider(args.output, args.rich_ascii)
    if not result.rows:
        provider.display_no_data()
        return
    provider.display_results(result.rows, use_ascii=args.rich_ascii)


def _configure_logging(args: argparse.Namespace) -> None:
    import logging

    name = str(getattr(args, "log_level", "INFO")).upper()
    level = getattr(logging, name, None)
    if isinstance(level, int):
        logging.basicConfig(level=level)


def run(
    args: argparse.Namespace,
    adapter: ExplainCliAdapter,
    out: Optional[TextIO] = None,
) -> int:
    """Run one explain command and return its process exit code."""
    _configure_logging(args)
    if getattr(args, "is_async", False) and not getattr(
        adapter, "async_supported", True
    ):
        message = getattr(
            adapter,
            "async_unavailable_message",
            "--async is not supported by this backend.",
        )
        print("Error: %s" % message, file=sys.stderr)
        return EXIT_REFUSED
    stream = out if out is not None else sys.stdout
    with contextlib.redirect_stdout(stream):
        try:
            if getattr(args, "is_async", False):
                import asyncio

                runner = getattr(adapter, "run_coroutine", None)
                if runner is not None:
                    result = runner(_run_async(args, adapter))
                else:
                    result = asyncio.run(_run_async(args, adapter))
            else:
                result = _run_sync(args, adapter)
            _display(args, result)
            return EXIT_ACTION
        except (ExplainUsageError, NamedExpressionError) as error:
            print("Error: %s" % error, file=sys.stderr)
            return EXIT_USAGE
        except DatabaseError as error:
            print("Error: %s" % error, file=sys.stderr)
            return EXIT_EXECUTION
        except Exception as error:  # capability refusals and driver failures
            from ..dialect.exceptions import UnsupportedFeatureError

            if isinstance(error, UnsupportedFeatureError):
                print("Error: %s" % error, file=sys.stderr)
                return EXIT_REFUSED
            print("Error: %s" % error, file=sys.stderr)
            return EXIT_EXECUTION


def run_or_exit(
    args: argparse.Namespace,
    adapter: ExplainCliAdapter,
    out: Optional[TextIO] = None,
) -> None:
    """Run one explain command and turn a non-zero result into ``SystemExit``."""
    code = run(args, adapter, out=out)
    if code:
        raise SystemExit(code)


def _add_output_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o",
        "--output",
        choices=_OUTPUT_CHOICES,
        default="table",
        help="CLI output format (default: table)",
    )


def _add_explain_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--analyze", action="store_true", help="Execute and analyze")
    parser.add_argument("--verbose", action="store_true", help="Verbose plan output")
    parser.add_argument(
        "--costs",
        choices=("on", "off"),
        default="on",
        help="Include cost estimates (default: on)",
    )
    parser.add_argument("--buffers", action="store_true", help="Include buffer usage")
    parser.add_argument("--timing", action="store_true", help="Include timing")
    parser.add_argument("--settings", action="store_true", help="Include settings")
    parser.add_argument("--wal", action="store_true", help="Include WAL statistics")
    parser.add_argument(
        "--plan-format",
        choices=tuple(value.value.lower() for value in ExplainFormat),
        default=None,
        help="Plan format understood by the backend (default: no FORMAT clause)",
    )
    parser.add_argument(
        "--suggested-format",
        action="store_true",
        help="Use the dialect's suggested plan format when none is named",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the generated EXPLAIN SQL and parameters without executing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow EXPLAIN ANALYZE to execute a DML statement",
    )
    parser.add_argument(
        "--param",
        action="append",
        metavar="KEY=VALUE",
        default=[],
        dest="params",
        help="Named-query parameter; repeatable",
    )


def register(subparsers: Any, adapter: ExplainCliAdapter) -> argparse.ArgumentParser:
    """Register the ``explain`` command and return its parser."""
    parser = subparsers.add_parser(
        "explain",
        help="Explain one SQL statement or named query",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""The plan comes from the backend's own EXPLAIN grammar. An
already-EXPLAIN statement is refused rather than explained twice. Named
queries must resolve to an executable expression; clauses and DDL are refused.
EXPLAIN ANALYZE executes the statement, so use --force for DML.""",
    )
    _add_output_arg(parser)
    _add_explain_args(parser)
    parser.add_argument(
        "--named-query",
        default=None,
        metavar="MODULE.CALLABLE",
        help="Explain a named query/expression instead of a SQL string",
    )
    parser.add_argument(
        "sql",
        nargs="?",
        default=None,
        help="SQL statement to explain; omitted for --file, stdin or --named-query",
    )
    parser.add_argument(
        "-f",
        "--file",
        default=None,
        help="Path to a file containing the statement to explain",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="Set logging level (e.g., DEBUG, INFO)",
    )
    parser.add_argument(
        "--rich-ascii",
        action="store_true",
        help="Use ASCII characters for rich table borders",
    )
    adapter.add_connection_args(parser)
    return parser


__all__ = [
    "EXIT_ACTION",
    "EXIT_REFUSED",
    "EXIT_USAGE",
    "EXIT_EXECUTION",
    "EXPLAINABLE_STATEMENTS",
    "ExplainCliAdapter",
    "ExplainUsageError",
    "register",
    "run",
    "run_or_exit",
]
