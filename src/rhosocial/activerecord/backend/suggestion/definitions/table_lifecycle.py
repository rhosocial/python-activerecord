# src/rhosocial/activerecord/backend/suggestion/definitions/table_lifecycle.py
"""Typed requests for the CREATE TABLE / DROP TABLE suggestion pair."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Tuple

from ...expression.objects import Table
from .partition import PartitionProperty


def _validate_lifecycle(request: Any) -> None:
    """Normalize report names and require a real table reference when present."""
    table = request.table
    if table is not None and not isinstance(table, Table):
        raise TypeError("table must be an expression Table reference, not a string or bare name")
    requested = tuple(PartitionProperty(item) for item in request.requested)
    object.__setattr__(request, "requested", requested)


@dataclass(frozen=True)
class _TableLifecycleRequest:
    table: Any = None
    requested: Tuple[PartitionProperty, ...] = ()

    def __post_init__(self) -> None:
        _validate_lifecycle(self)


@dataclass(frozen=True)
class CreateTableRequest(_TableLifecycleRequest):
    """A CREATE TABLE suggestion request carrying its table reference."""


@dataclass(frozen=True)
class DropTableRequest(_TableLifecycleRequest):
    """A DROP TABLE suggestion request carrying its table reference."""


__all__ = ["CreateTableRequest", "DropTableRequest"]
