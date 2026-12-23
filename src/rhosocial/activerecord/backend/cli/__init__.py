# src/rhosocial/activerecord/backend/cli/__init__.py
"""Shared backend-CLI helpers.

Backend command-line interfaces (``python -m rhosocial.activerecord.backend
.impl.<engine>``) live in their own repositories. This package holds the pieces
they share, so one command's vocabulary, request construction, output and exit
codes are written once while each backend keeps its own connection flags and
expression factories.
"""

from .partition import (
    EXIT_ABSENT,
    EXIT_ACTION,
    EXIT_EXECUTION,
    EXIT_NO_ACTION,
    EXIT_REFUSED,
    EXIT_USAGE,
    OPERATION_PROBES,
    PartitionCliAdapter,
    register,
    run,
    run_or_exit,
)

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
