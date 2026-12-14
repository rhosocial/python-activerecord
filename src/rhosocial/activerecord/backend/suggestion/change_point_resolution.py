# src/rhosocial/activerecord/backend/suggestion/change_point_resolution.py
"""Resolve a migration change-point request to its protocol and answer.

The dispatch is on the request *class*, one branch per family -- never on an
operation string. A dialect that does not implement the family's protocol gets
``implemented=False`` with no answer: a structural skip, not an ``absent``
value.
"""

from __future__ import annotations

from typing import Any, Callable

from .definitions.change_plan import (
    ChangePointAnswerBase,
    ChangePointSuggestionResolution,
    ColumnReorderRequest,
    ColumnReorderSuggestion,
    PartitionSchemeChangeRequest,
    PartitionSchemeChangeSuggestion,
    TableConstraintChangeRequest,
    TableConstraintChangeSuggestion,
    TableIndexChangeRequest,
    TableIndexChangeSuggestion,
)
from .protocols.column_reorder_suggestion import ColumnReorderSuggestionSupport
from .protocols.partition_scheme_change_suggestion import PartitionSchemeChangeSuggestionSupport
from .protocols.table_constraint_change_suggestion import TableConstraintChangeSuggestionSupport
from .protocols.table_index_change_suggestion import TableIndexChangeSuggestionSupport


def _resolve(
    dialect: Any,
    protocol: type,
    request: Any,
    call: Callable[[Any, Any], ChangePointAnswerBase],
    answer_type: type,
    method: str,
) -> ChangePointSuggestionResolution:
    if not isinstance(dialect, protocol):
        return ChangePointSuggestionResolution(implemented=False)
    answer = call(dialect, request)
    if not isinstance(answer, answer_type):
        raise TypeError(
            f"{type(dialect).__name__} must answer {method} with "
            f"{answer_type.__name__}, got {type(answer).__name__}"
        )
    return ChangePointSuggestionResolution(implemented=True, answer=answer)


def resolve_change_point(
    dialect: Any, request: Any
) -> ChangePointSuggestionResolution:
    """Resolve one of the four change-point requests."""
    if isinstance(request, ColumnReorderRequest):
        return _resolve(
            dialect,
            ColumnReorderSuggestionSupport,
            request,
            lambda target, req: target.suggest_column_reorder(req),
            ColumnReorderSuggestion,
            "suggest_column_reorder",
        )
    if isinstance(request, TableIndexChangeRequest):
        return _resolve(
            dialect,
            TableIndexChangeSuggestionSupport,
            request,
            lambda target, req: target.suggest_table_index_change(req),
            TableIndexChangeSuggestion,
            "suggest_table_index_change",
        )
    if isinstance(request, TableConstraintChangeRequest):
        return _resolve(
            dialect,
            TableConstraintChangeSuggestionSupport,
            request,
            lambda target, req: target.suggest_table_constraint_change(req),
            TableConstraintChangeSuggestion,
            "suggest_table_constraint_change",
        )
    if isinstance(request, PartitionSchemeChangeRequest):
        return _resolve(
            dialect,
            PartitionSchemeChangeSuggestionSupport,
            request,
            lambda target, req: target.suggest_partition_scheme_change(req),
            PartitionSchemeChangeSuggestion,
            "suggest_partition_scheme_change",
        )
    raise TypeError(f"not a change-point request: {type(request).__name__}")


__all__ = ["resolve_change_point"]
