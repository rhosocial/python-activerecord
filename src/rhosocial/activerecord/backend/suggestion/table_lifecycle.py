# src/rhosocial/activerecord/backend/suggestion/table_lifecycle.py
"""Capability-derived CREATE TABLE / DROP TABLE answer constructors.

These helpers do not implement a suggestion protocol. A backend explicitly
composes its own suggestion mixin and may use these constructors when the generic
inline lifecycle answer matches its capabilities.
"""

from __future__ import annotations

from typing import Any

from ..expression.objects import Table
from ..expression.statements import DropTableStatement
from .definitions import (
    CreateTableSuggestion,
    DropTableSuggestion,
    PartitionOperation,
    PartitionProperty,
    PartitionTableDropSuggestion,
    SuggestionAnswerStatus,
    SuggestionValueState,
    partition_property_reports,
)


def _supported(dialect: Any, probe_name: str) -> bool:
    probe = getattr(dialect, probe_name, None)
    return bool(probe()) if callable(probe) else False


def _transactional_ddl(dialect: Any) -> bool:
    return _supported(dialect, "supports_transactional_ddl")


def _field(request: Any, name: str) -> Any:
    if isinstance(request, dict):
        return request.get(name)
    return getattr(request, name, None)


def create_table_answer(dialect: Any, request: Any) -> CreateTableSuggestion:
    """Absorb an inline CREATE TABLE declaration when the capability exists."""
    table = _field(request, "table")
    supported = isinstance(table, Table) and _supported(dialect, "supports_create_table")
    requested = _field(request, "requested") or ()
    reports = partition_property_reports(
        requested,
        (PartitionProperty.TABLE,) if isinstance(table, Table) else (),
        {
            name: "a CREATE TABLE suggestion needs an expression Table reference"
            for name in requested
        },
    )
    return CreateTableSuggestion(
        status=(SuggestionAnswerStatus.SATISFIED if supported else SuggestionAnswerStatus.REFUSED),
        state=SuggestionValueState.ABSORBED if supported else SuggestionValueState.ABSENT,
        inline=supported,
        transactional_ddl=_transactional_ddl(dialect),
        property_reports=reports,
    )


def drop_table_answer(dialect: Any, request: Any) -> DropTableSuggestion:
    """Build the inline DROP TABLE statement from the supplied table reference."""
    if isinstance(request, DropTableStatement):
        statement = request
        table = request.table
    else:
        table = _field(request, "table")
        statement = DropTableStatement(dialect, table) if isinstance(table, Table) else None
    supported = statement is not None and _supported(dialect, "supports_drop_table")
    requested = _field(request, "requested") or ()
    reports = partition_property_reports(
        requested,
        (PartitionProperty.TABLE,) if table is not None else (),
        {
            name: (
                "no table was supplied"
                if name is PartitionProperty.TABLE
                else "the requested DROP TABLE property is unavailable"
            )
            for name in requested
        },
    )
    return DropTableSuggestion(
        status=(SuggestionAnswerStatus.SATISFIED if supported else SuggestionAnswerStatus.REFUSED),
        state=SuggestionValueState.VALUED if supported else SuggestionValueState.ABSENT,
        statements=(statement,) if supported else (),
        inline=supported,
        transactional_ddl=_transactional_ddl(dialect),
        property_reports=reports,
    )


def partition_table_drop_answer(dialect: Any, request: Any) -> PartitionTableDropSuggestion:
    """Adapt the independent DROP TABLE answer to the partition operation value."""
    answer = drop_table_answer(dialect, request)
    refused = answer.status is SuggestionAnswerStatus.REFUSED
    return PartitionTableDropSuggestion(
        status=answer.status,
        state=answer.state,
        operations=answer.statements,
        alternatives=(PartitionOperation.TABLE_DROP,) if refused else (),
        property_reports=answer.property_reports,
    )


__all__ = ["create_table_answer", "drop_table_answer", "partition_table_drop_answer"]
