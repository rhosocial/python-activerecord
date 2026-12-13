# src/rhosocial/activerecord/backend/base/retry.py
"""When may a backend replay a statement after a transient failure?

Replaying is only safe when the caller opted in: the failed statement may
already have taken effect on the server (a committed INSERT, a procedure's
first half) and losing the connection does not undo it. SQL text is not
classified here -- proving that a statement has no side effects would have to
rule out data-modifying CTEs, sequences, stored procedures and user functions,
which text cannot do reliably.

The policy lives in the connection configuration's ``options`` so a
backend-specific config keeps its own fields::

    ConnectionConfig(options={"retry_on_transient": True})

A backend's execute retry loop must call :func:`retry_allowed` before replaying
the same statement.
"""

from typing import Any

__all__ = ["retry_allowed"]


def retry_allowed(backend: Any) -> bool:
    """Whether *backend* may replay a statement after a transient failure.

    False is the safe default: a lost connection says nothing about whether
    the statement's effects reached the server before it died.
    """
    config = getattr(backend, "config", None)
    options = getattr(config, "options", None) or {}
    return bool(options.get("retry_on_transient", False))
