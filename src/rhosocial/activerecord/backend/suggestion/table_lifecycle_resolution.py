# src/rhosocial/activerecord/backend/suggestion/table_lifecycle_resolution.py
"""Resolve one table lifecycle operation to its protocol and typed answer.

Every CREATE / DROP / ALTER operation has its own request class, its own
protocol and its own ``suggest_*`` method; the table below is the single
definition of that pairing.  It is keyed by the request class, never by a
writable field: ``request.operation`` is only a read-only projection of the
class.

A dialect that does not implement an operation's protocol gets
``implemented=False`` -- a structural skip, not an ``absent`` value: the
decision point does not exist for this backend.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Tuple

from .definitions import (
    AlterAddColumnRequest,
    AlterAddColumnSuggestion,
    AlterAddConstraintRequest,
    AlterAddConstraintSuggestion,
    AlterAddIndexRequest,
    AlterAddIndexSuggestion,
    AlterAddPrimaryKeyRequest,
    AlterAddPrimaryKeySuggestion,
    AlterAlterSequenceRequest,
    AlterAlterSequenceSuggestion,
    AlterCommentRequest,
    AlterCommentSuggestion,
    AlterCreateSequenceRequest,
    AlterCreateSequenceSuggestion,
    AlterDropColumnRequest,
    AlterDropColumnSuggestion,
    AlterDropConstraintRequest,
    AlterDropConstraintSuggestion,
    AlterDropIndexRequest,
    AlterDropIndexSuggestion,
    AlterDropPrimaryKeyRequest,
    AlterDropPrimaryKeySuggestion,
    AlterDropSequenceRequest,
    AlterDropSequenceSuggestion,
    AlterModifyColumnRequest,
    AlterModifyColumnSuggestion,
    AlterPartitionRequest,
    AlterPartitionSuggestion,
    AlterRenameColumnRequest,
    AlterRenameColumnSuggestion,
    AlterRenameConstraintRequest,
    AlterRenameConstraintSuggestion,
    AlterRenameIndexRequest,
    AlterRenameIndexSuggestion,
    AlterRenameTableRequest,
    AlterRenameTableSuggestion,
    AlterReorderColumnRequest,
    AlterReorderColumnSuggestion,
    AlterRequestBase,
    AlterSuggestionResolution,
    AlterTableOperation,
    AlterTableOptionsRequest,
    AlterTableOptionsSuggestion,
    CreateTableRequest,
    CreateTableSuggestion,
    DropTableRequest,
    DropTableSuggestion,
    TableSuggestionResolution,
)
from .protocols import (
    AlterAddColumnSuggestionSupport,
    AlterAddConstraintSuggestionSupport,
    AlterAddIndexSuggestionSupport,
    AlterAddPrimaryKeySuggestionSupport,
    AlterAlterSequenceSuggestionSupport,
    AlterCommentSuggestionSupport,
    AlterCreateSequenceSuggestionSupport,
    AlterDropColumnSuggestionSupport,
    AlterDropConstraintSuggestionSupport,
    AlterDropIndexSuggestionSupport,
    AlterDropPrimaryKeySuggestionSupport,
    AlterDropSequenceSuggestionSupport,
    AlterModifyColumnSuggestionSupport,
    AlterPartitionSuggestionSupport,
    AlterRenameColumnSuggestionSupport,
    AlterRenameConstraintSuggestionSupport,
    AlterRenameIndexSuggestionSupport,
    AlterRenameTableSuggestionSupport,
    AlterReorderColumnSuggestionSupport,
    AlterTableOptionsSuggestionSupport,
    CreateTableSuggestionSupport,
    DropTableSuggestionSupport,
)

#: One entry per request class: (protocol, the call that invokes its method, value class).
_Entry = Tuple[type, Callable[[Any, Any], Any], type]
_REQUEST_PROTOCOLS: Dict[type, _Entry] = {
    # Table lifecycle.
    CreateTableRequest: (
        CreateTableSuggestionSupport,
        lambda dialect, request: dialect.suggest_create_table(request),
        CreateTableSuggestion,
    ),
    DropTableRequest: (
        DropTableSuggestionSupport,
        lambda dialect, request: dialect.suggest_drop_table(request),
        DropTableSuggestion,
    ),
    # ALTER operations.
    AlterAddColumnRequest: (
        AlterAddColumnSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_add_column(request),
        AlterAddColumnSuggestion,
    ),
    AlterDropColumnRequest: (
        AlterDropColumnSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_drop_column(request),
        AlterDropColumnSuggestion,
    ),
    AlterRenameColumnRequest: (
        AlterRenameColumnSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_rename_column(request),
        AlterRenameColumnSuggestion,
    ),
    AlterModifyColumnRequest: (
        AlterModifyColumnSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_modify_column(request),
        AlterModifyColumnSuggestion,
    ),
    AlterReorderColumnRequest: (
        AlterReorderColumnSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_reorder_column(request),
        AlterReorderColumnSuggestion,
    ),
    AlterAddIndexRequest: (
        AlterAddIndexSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_add_index(request),
        AlterAddIndexSuggestion,
    ),
    AlterDropIndexRequest: (
        AlterDropIndexSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_drop_index(request),
        AlterDropIndexSuggestion,
    ),
    AlterRenameIndexRequest: (
        AlterRenameIndexSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_rename_index(request),
        AlterRenameIndexSuggestion,
    ),
    AlterAddConstraintRequest: (
        AlterAddConstraintSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_add_constraint(request),
        AlterAddConstraintSuggestion,
    ),
    AlterDropConstraintRequest: (
        AlterDropConstraintSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_drop_constraint(request),
        AlterDropConstraintSuggestion,
    ),
    AlterRenameConstraintRequest: (
        AlterRenameConstraintSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_rename_constraint(request),
        AlterRenameConstraintSuggestion,
    ),
    AlterAddPrimaryKeyRequest: (
        AlterAddPrimaryKeySuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_add_primary_key(request),
        AlterAddPrimaryKeySuggestion,
    ),
    AlterDropPrimaryKeyRequest: (
        AlterDropPrimaryKeySuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_drop_primary_key(request),
        AlterDropPrimaryKeySuggestion,
    ),
    AlterCommentRequest: (
        AlterCommentSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_comment(request),
        AlterCommentSuggestion,
    ),
    AlterCreateSequenceRequest: (
        AlterCreateSequenceSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_create_sequence(request),
        AlterCreateSequenceSuggestion,
    ),
    AlterDropSequenceRequest: (
        AlterDropSequenceSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_drop_sequence(request),
        AlterDropSequenceSuggestion,
    ),
    AlterAlterSequenceRequest: (
        AlterAlterSequenceSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_alter_sequence(request),
        AlterAlterSequenceSuggestion,
    ),
    AlterPartitionRequest: (
        AlterPartitionSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_partition(request),
        AlterPartitionSuggestion,
    ),
    AlterTableOptionsRequest: (
        AlterTableOptionsSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_table_options(request),
        AlterTableOptionsSuggestion,
    ),
    AlterRenameTableRequest: (
        AlterRenameTableSuggestionSupport,
        lambda dialect, request: dialect.suggest_alter_rename_table(request),
        AlterRenameTableSuggestion,
    ),
}


def resolve_table_suggestion(dialect: Any, request: Any) -> TableSuggestionResolution:
    """Consume one table lifecycle suggestion, keeping structure distinct.

    Each operation has its own request class, protocol and method.  A dialect
    that does not implement the operation's protocol gets ``implemented=False``
    -- that is a structural skip, not an ``absent`` value: the decision point
    does not exist for this backend.  When the protocol is present, the
    backend's answer is carried through unchanged; its ``status``/``state``
    vocabulary already distinguishes a valued chain, an absorbed answer, no
    action and a refusal with alternatives.
    """
    entry = _REQUEST_PROTOCOLS.get(type(request))
    if entry is None:
        raise TypeError(
            "no table lifecycle suggestion protocol for "
            f"{type(request).__name__}; pass one of the table lifecycle request classes"
        )
    protocol, invoke, value_class = entry
    if not isinstance(dialect, protocol):
        return TableSuggestionResolution(implemented=False)
    answer = invoke(dialect, request)
    if not isinstance(answer, value_class):
        raise TypeError(
            f"{type(dialect).__name__} must answer {type(request).__name__} with "
            f"{value_class.__name__}, got {type(answer).__name__}"
        )
    return TableSuggestionResolution(implemented=True, answer=answer)


def resolve_alter_suggestion(dialect: Any, request: Any) -> AlterSuggestionResolution:
    """Resolve one per-operation ALTER request.

    The registry is the same as :func:`resolve_table_suggestion`; this entry
    point only rejects a non-ALTER request so a caller cannot ask the ALTER
    name about a CREATE or DROP.
    """
    if not isinstance(request, AlterRequestBase):
        raise TypeError(
            f"resolve_alter_suggestion takes an ALTER request, got {type(request).__name__}"
        )
    resolution = resolve_table_suggestion(dialect, request)
    return AlterSuggestionResolution(implemented=resolution.implemented, answer=resolution.answer)


__all__ = [
    "resolve_table_suggestion",
    "resolve_alter_suggestion",
    "AlterTableOperation",
]
