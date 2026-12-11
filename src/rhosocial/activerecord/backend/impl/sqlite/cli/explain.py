# src/rhosocial/activerecord/backend/impl/sqlite/cli/explain.py
"""explain subcommand - SQLite adapter for the shared backend CLI."""

from __future__ import annotations

import argparse
from typing import Any

from rhosocial.activerecord.backend.cli import explain as explain_cli
from rhosocial.activerecord.backend.impl.sqlite.backend.async_backend import (
    AsyncSQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.backend.backend import SQLiteBackend

from .connection import add_connection_args, resolve_connection_config_from_args

__all__ = ["SQLiteExplainCliAdapter", "create_parser", "handle"]


class SQLiteExplainCliAdapter:
    """SQLite's half of the shared explain command."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add the SQLite connection flags to *parser*."""
        add_connection_args(parser)

    def open_sync_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected SQLite backend for *args*."""
        return SQLiteBackend(connection_config=resolve_connection_config_from_args(args))

    def open_async_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected asynchronous SQLite backend for *args*."""
        return AsyncSQLiteBackend(connection_config=resolve_connection_config_from_args(args))


_ADAPTER = SQLiteExplainCliAdapter()


def create_parser(subparsers):
    """Register the shared ``explain`` command with the SQLite adapter."""
    return explain_cli.register(subparsers, _ADAPTER)


def handle(args):
    """Run one ``explain`` command and translate its exit code to the shell."""
    explain_cli.run_or_exit(args, _ADAPTER)
