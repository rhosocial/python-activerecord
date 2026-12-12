# src/rhosocial/activerecord/migration/alter_plan.py
"""Build the backend ALTER request from two declarations, then materialise it.

The migration layer used to turn a declaration diff into a handful of
syntax-level actions by itself.  A type change reached ``AlterColumnAction``
carrying only the new type, so every backend whose grammar needs the whole
column definition either emitted SQL the server rejects (MySQL/MariaDB/
ClickHouse) or refused late.  This module replaces that route with the two
steps the backend contract already defines:

* :func:`build_alter_request` describes the difference as facts
  (``AlterTableRequest`` shapes), and
* :func:`materialise_alter` consumes the backend's ``AlterTableSuggestion``:
  a step that carries its own statement is used verbatim, and a step the
  backend left for the declaration holder is materialised here.

A step this layer cannot spell safely stays un-materialised and is reported;
``alter_table_ddl_plan`` then refuses the whole chain instead of applying half
of it.  No SQL is rendered here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..backend.expression.objects import Index, Table
from ..backend.expression.statements import (
    AddColumnAction,
    AddIndexAction,
    AddTableConstraintAction,
    AlterColumnAction,
    AlterTableStatement,
    ColumnAlterOperation,
    CommentOnStatement,
    CommentObjectType,
    DropColumnAction,
    DropIndexAction,
    DropTableConstraintAction,
    ModifyColumnAction,
    RenameColumnAction,
    TableConstraint,
    TableForeignKeyConstraint,
    TablePrimaryKeyConstraint,
    TableUniqueConstraint,
)
from ..backend.suggestion import (
    AlterStepRole,
    AlterTableProperty,
    AlterTableRequest,
    ColumnChangeShape,
    ColumnPositionKind,
    CommentChangeShape,
    CommentTarget,
    ConstraintChangeShape,
    ConstraintKind,
    IndexChangeShape,
    TableObjectOperation,
    TableOptionsChangeShape,
)
from ..base.derivation import _TableDeriver, _indexes, _table_options
from .schema_change import _freeze, _freeze_column_option

__all__ = [
    "AlterPlanUnresolved",
    "UnsupportedAlterRequest",
    "build_alter_request",
    "materialise_alter",
    "answer_refusal",
]


@dataclass(frozen=True)
class AlterPlanUnresolved:
    """One reason the ALTER chain cannot be executed as planned.

    The shape matches ``ResolvedSuggestion`` closely enough for
    ``AlterTableRefusedError`` and its callers: ``protocol``, ``state`` and
    ``reason`` are the fields they read.
    """

    protocol: str
    state: str = "unsupported"
    reason: str = ""
    point: Any = None
    alternatives: Tuple[str, ...] = ()
    operations: Tuple[Any, ...] = ()
    property_reports: Tuple[Any, ...] = ()

    @property
    def label(self) -> str:
        """A short, SQL-free name for this unresolved plan entry."""
        return "alter_table"

    @property
    def is_actionable(self) -> bool:
        return False

    def operations_or_none(self) -> Optional[Tuple[Any, ...]]:
        return None


class UnsupportedAlterRequest(Exception):
    """A declaration change outside this planner's vocabulary."""


# -- request construction ---------------------------------------------------


def build_alter_request(
    old_source: Any,
    new_source: Any,
    dialect: Any,
    td: Any,
) -> AlterTableRequest:
    """Describe the old鈫抧ew difference as backend-facing shapes."""
    table = Table(dialect, td.table_name, schema_name=new_source.schema_name())
    include_comments = _supports(dialect, "supports_column_comment")

    old_columns = _column_map(old_source, dialect, include_comments)
    new_columns = _column_map(new_source, dialect, include_comments)
    columns = _column_shapes(old_source, new_source, td, old_columns, new_columns, dialect)

    indexes = _index_changes(old_source, new_source, dialect)
    constraints, primary_key = _constraint_changes(old_source, new_source, dialect)
    comments = _comment_changes(old_source, new_source, td, include_comments)
    table_options = _table_options_change(old_source, new_source)

    if td.partition_changed:
        raise UnsupportedAlterRequest(
            "the partition scheme changed; partition maintenance is planned by "
            "the partition API, not by ALTER TABLE"
        )

    requested: List[AlterTableProperty] = []
    if columns:
        requested.append(AlterTableProperty.COLUMNS)
    if indexes:
        requested.append(AlterTableProperty.INDEXES)
    if constraints:
        requested.append(AlterTableProperty.CONSTRAINTS)
    if primary_key is not None:
        requested.append(AlterTableProperty.PRIMARY_KEY)
    if comments:
        requested.append(AlterTableProperty.COMMENTS)
    if table_options is not None:
        requested.append(AlterTableProperty.TABLE_OPTIONS)

    if not requested:
        raise UnsupportedAlterRequest(
            "the declarations differ outside the ALTER vocabulary; no "
            "column, index, constraint, comment or table-option change was found"
        )

    return AlterTableRequest(
        table=table,
        columns=tuple(columns),
        indexes=tuple(indexes),
        constraints=tuple(constraints),
        primary_key=primary_key,
        comments=tuple(comments),
        table_options=table_options,
        requested=tuple(requested),
    )


def _column_map(source: Any, dialect: Any, include_comments: bool) -> Dict[str, Any]:
    return {
        column.name: column
        for column in _TableDeriver(source, dialect).column_definitions(
            include_comments=include_comments
        )
    }


def _column_shapes(
    old_source: Any,
    new_source: Any,
    td: Any,
    old_columns: Dict[str, Any],
    new_columns: Dict[str, Any],
    dialect: Any,
) -> List[ColumnChangeShape]:
    from ..backend.schema.differ import ColumnChangeKind

    shapes: List[ColumnChangeShape] = []
    for change in sorted(td.column_diffs, key=lambda item: item.column_name):
        if change.kind is ColumnChangeKind.ADD:
            declaration = new_columns.get(change.column_name)
            if declaration is not None:
                shapes.append(
                    ColumnChangeShape(
                        change.column_name,
                        TableObjectOperation.CREATE,
                        new_declaration=declaration,
                    )
                )
        elif change.kind is ColumnChangeKind.DROP:
            shapes.append(ColumnChangeShape(change.column_name, TableObjectOperation.DROP))
        elif change.kind is ColumnChangeKind.RENAME and change.new_name:
            shapes.append(
                ColumnChangeShape(
                    change.column_name,
                    TableObjectOperation.RENAME,
                    new_name=change.new_name,
                    old_declaration=old_columns.get(change.column_name),
                    new_declaration=new_columns.get(change.new_name),
                )
            )
        elif change.kind is ColumnChangeKind.MODIFY:
            old_declaration = old_columns.get(change.column_name)
            new_declaration = new_columns.get(change.column_name)
            shapes.append(
                ColumnChangeShape(
                    change.column_name,
                    TableObjectOperation.ALTER,
                    old_declaration=old_declaration,
                    new_declaration=new_declaration,
                    data_change=_python_type_changed(change),
                )
            )

    if td.reordered_columns:
        new_order = [new_source.column_name(field) for field in new_source.ddl_field_names()]
        for name in sorted(td.reordered_columns, key=new_order.index):
            index = new_order.index(name)
            if index == 0:
                kind, neighbour = ColumnPositionKind.FIRST, None
            else:
                kind, neighbour = ColumnPositionKind.AFTER, new_order[index - 1]
            shapes.append(
                ColumnChangeShape(
                    name,
                    TableObjectOperation.REORDER,
                    new_declaration=new_columns.get(name),
                    position=_position(kind, neighbour),
                )
            )
    return shapes


def _position(kind: ColumnPositionKind, neighbour: Optional[str]) -> Any:
    from ..backend.suggestion import ColumnPosition

    return ColumnPosition(kind, neighbour)


def _python_type_changed(change: Any) -> bool:
    old = getattr(change, "old", None)
    new = getattr(change, "new", None)
    if old is None or new is None:
        return False
    return getattr(old, "python_type", None) is not getattr(new, "python_type", None)


def _index_changes(old_source: Any, new_source: Any, dialect: Any) -> List[IndexChangeShape]:
    old = _index_map(old_source)
    new = _index_map(new_source)
    shapes: List[IndexChangeShape] = []
    for name in sorted(set(old) | set(new)):
        if name not in new:
            shapes.append(
                IndexChangeShape(name, TableObjectOperation.DROP, old_declaration=old[name])
            )
        elif name not in old:
            shapes.append(
                IndexChangeShape(name, TableObjectOperation.CREATE, declaration=new[name])
            )
        elif _index_signature(old[name], dialect) != _index_signature(new[name], dialect):
            shapes.append(
                IndexChangeShape(
                    name,
                    TableObjectOperation.ALTER,
                    declaration=new[name],
                    old_declaration=old[name],
                )
            )
    return shapes


def _index_map(source: Any) -> Dict[str, Any]:
    """Every declared index, keyed by name; the table-level declaration wins."""
    result: Dict[str, Any] = {}
    for index in _indexes(source):
        result[index.name] = index
    return result


def _index_signature(index: Any, dialect: Any) -> Tuple[Any, ...]:
    condition = index.partial_condition
    if callable(condition) and not hasattr(condition, "to_sql"):
        condition = condition(dialect)
    return (
        tuple(_freeze(column) for column in index.columns),
        bool(index.unique),
        index.type,
        tuple(index.include_columns or ()),
        index.tablespace,
        bool(index.if_exists),
        index.concurrent,
        _freeze(condition),
    )


def _constraint_changes(
    old_source: Any, new_source: Any, dialect: Any
) -> Tuple[List[ConstraintChangeShape], Optional[ConstraintChangeShape]]:
    old = _constraint_map(old_source)
    new = _constraint_map(new_source)
    shapes: List[ConstraintChangeShape] = []
    for key in sorted(set(old) | set(new)):
        if key not in new:
            kind, columns, references, declaration = old[key]
            shapes.append(
                ConstraintChangeShape(
                    kind,
                    TableObjectOperation.DROP,
                    name=declaration.name,
                    columns=columns,
                    references=references,
                    old_declaration=declaration,
                )
            )
        elif key not in old:
            kind, columns, references, declaration = new[key]
            shapes.append(
                ConstraintChangeShape(
                    kind,
                    TableObjectOperation.CREATE,
                    name=declaration.name,
                    columns=columns,
                    references=references,
                    declaration=declaration,
                )
            )
        else:
            old_kind, old_columns, old_references, old_declaration = old[key]
            new_kind, new_columns, new_references, new_declaration = new[key]
            if (
                old_columns != new_columns
                or old_references != new_references
                or _freeze(old_declaration) != _freeze(new_declaration)
            ):
                shapes.append(
                    ConstraintChangeShape(
                        new_kind,
                        TableObjectOperation.ALTER,
                        name=new_declaration.name,
                        columns=new_columns,
                        references=new_references,
                        old_declaration=old_declaration,
                        declaration=new_declaration,
                    )
                )

    old_pk = tuple(old_source.primary_key_columns())
    new_pk = tuple(new_source.primary_key_columns())
    primary_key = None
    if old_pk != new_pk:
        if not old_pk or not new_pk:
            raise UnsupportedAlterRequest(
                "a primary key added to or removed from an existing table needs "
                "a declared constraint and an explicit migration"
            )
        primary_key = ConstraintChangeShape(
            ConstraintKind.PRIMARY_KEY,
            TableObjectOperation.ALTER,
            columns=new_pk,
            old_declaration=_primary_key_declaration(old_pk, dialect),
            declaration=_primary_key_declaration(new_pk, dialect),
        )
    return shapes, primary_key


def _primary_key_declaration(columns: Sequence[str], dialect: Any) -> Any:
    return TableConstraint(dialect, branch=TablePrimaryKeyConstraint(dialect, list(columns)))


def _constraint_map(source: Any) -> Dict[str, Tuple[Any, Tuple[str, ...], Optional[str], Any]]:
    result: Dict[str, Tuple[Any, Tuple[str, ...], Optional[str], Any]] = {}
    for constraint in source.table_constraints():
        branch = constraint.branch
        if isinstance(branch, TablePrimaryKeyConstraint):
            kind, columns = ConstraintKind.PRIMARY_KEY, tuple(branch.columns)
        elif isinstance(branch, TableUniqueConstraint):
            kind, columns = ConstraintKind.UNIQUE, tuple(branch.columns)
        elif isinstance(branch, TableForeignKeyConstraint):
            kind, columns = ConstraintKind.FOREIGN_KEY, tuple(branch.columns)
        else:
            kind, columns = ConstraintKind.CHECK, ()
        references = None
        target = getattr(branch, "references", None)
        if target is not None:
            target_table, target_columns = target
            references = f"{target_table.name}({','.join(target_columns or ())})"
        key = constraint.name or f"{kind.value}:{','.join(columns)}"
        result[key] = (kind, columns, references, constraint)
    return result


def _comment_changes(
    old_source: Any,
    new_source: Any,
    td: Any,
    inline_comments: bool,
) -> List[CommentChangeShape]:
    shapes: List[CommentChangeShape] = []

    old_table = old_source.table_comment()
    new_table = new_source.table_comment()
    if old_table != new_table:
        shapes.append(
            CommentChangeShape(
                CommentTarget.TABLE,
                TableObjectOperation.ALTER,
                old_text=old_table,
                new_text=new_table,
                clear=new_table is None,
            )
        )

    old_fields = {old_source.column_name(field): field for field in old_source.ddl_field_names()}
    new_fields = {new_source.column_name(field): field for field in new_source.ddl_field_names()}
    common = sorted(set(old_fields) & set(new_fields))
    for column in common:
        old_text = old_source.column_comment(old_fields[column])
        new_text = new_source.column_comment(new_fields[column])
        if old_text != new_text:
            shapes.append(
                CommentChangeShape(
                    CommentTarget.COLUMN,
                    TableObjectOperation.ALTER,
                    column=column,
                    old_text=old_text,
                    new_text=new_text,
                )
            )

    if not inline_comments:
        for column in sorted(set(new_fields) - set(old_fields)):
            text = new_source.column_comment(new_fields[column])
            if text is not None:
                shapes.append(
                    CommentChangeShape(
                        CommentTarget.COLUMN,
                        TableObjectOperation.ALTER,
                        column=column,
                        new_text=text,
                    )
                )
    return shapes


def _table_options_change(old_source: Any, new_source: Any) -> Optional[TableOptionsChangeShape]:
    old = _table_options(old_source)
    new = _table_options(new_source)
    if _freeze_column_option(old) == _freeze_column_option(new):
        return None
    return TableOptionsChangeShape(old=old, new=new, changed=("options",))


# -- suggestion consumption -------------------------------------------------


def materialise_alter(
    answer: Any,
    request: AlterTableRequest,
    dialect: Any,
    td: Any,
) -> Tuple[List[Any], List[AlterPlanUnresolved]]:
    """Turn the suggestion's steps into executable statements where safe."""
    statements: List[Any] = []
    unresolved: List[AlterPlanUnresolved] = []
    table = request.table

    for step in answer.steps:
        if step.statement is not None:
            statements.append(step.statement)
            continue
        built = _materialise_step(step, request, dialect, table, td)
        if built is None:
            unresolved.append(_step_unresolved(step))
            continue
        if isinstance(built, (list, tuple)):
            statements.extend(built)
        else:
            statements.append(built)

    unresolved.extend(_coverage_refusals(request, answer))
    return statements, unresolved


def _materialise_step(
    step: Any,
    request: AlterTableRequest,
    dialect: Any,
    table: Any,
    td: Any,
) -> Any:
    role = step.role

    if role is AlterStepRole.ADD_COLUMN:
        shape = _column_shape(request, step.target, TableObjectOperation.CREATE)
        if shape is not None and shape.new_declaration is not None:
            return AlterTableStatement(
                dialect, table, AddColumnAction(dialect, shape.new_declaration)
            )
        return None

    if role is AlterStepRole.DROP_COLUMN:
        return AlterTableStatement(dialect, table, DropColumnAction(dialect, step.target))

    if role is AlterStepRole.RENAME_COLUMN:
        shape = _rename_shape(request, step.target)
        if shape is None or not _supports(dialect, "supports_rename_column"):
            return None
        return AlterTableStatement(
            dialect,
            table,
            RenameColumnAction(
                dialect, old_name=shape.name, new_name=shape.new_name
            ),
        )

    if role is AlterStepRole.MODIFY_COLUMN:
        shape = _column_shape(request, step.target, TableObjectOperation.ALTER)
        return _modify_statement(shape, dialect, table, False, None, td)

    if role is AlterStepRole.REORDER_COLUMN:
        shape = _column_shape(request, step.target, TableObjectOperation.REORDER)
        if shape is None or shape.position is None:
            return None
        first = shape.position.kind is ColumnPositionKind.FIRST
        return _modify_statement(
            shape,
            dialect,
            table,
            first,
            shape.position.after,
            td,
        )

    if role is AlterStepRole.ADD_INDEX:
        shape = _index_shape(request, step.target, TableObjectOperation.CREATE)
        if (
            shape is None
            or shape.declaration is None
            or not _supports(dialect, "supports_alter_table_index_actions")
        ):
            return None
        return AlterTableStatement(
            dialect, table, AddIndexAction(dialect, shape.declaration)
        )

    if role is AlterStepRole.DROP_INDEX:
        if not _supports(dialect, "supports_alter_table_index_actions"):
            return None
        return AlterTableStatement(
            dialect, table, DropIndexAction(dialect, Index(dialect, step.target))
        )

    if role is AlterStepRole.ADD_CONSTRAINT:
        shape = _constraint_shape(request, step.target, TableObjectOperation.CREATE)
        if shape is None or shape.declaration is None:
            return None
        return AlterTableStatement(
            dialect, table, AddTableConstraintAction(dialect, shape.declaration)
        )

    if role is AlterStepRole.DROP_CONSTRAINT:
        shape = _constraint_shape(request, step.target, TableObjectOperation.DROP)
        if shape is None:
            return None
        return AlterTableStatement(
            dialect,
            table,
            DropTableConstraintAction(
                dialect,
                constraint_name=shape.name,
                constraint=shape.old_declaration,
            ),
        )

    if role is AlterStepRole.COMMENT:
        shape = _comment_shape(request, step.target)
        if shape is None or not _supports(dialect, "supports_comment_on"):
            return None
        text = None if shape.clear else shape.new_text
        if shape.target is CommentTarget.TABLE:
            return CommentOnStatement(
                dialect, CommentObjectType.TABLE, table, text
            )
        return CommentOnStatement(
            dialect, CommentObjectType.COLUMN, table, text, column=shape.column
        )

    return None


def _modify_statement(
    shape: Optional[ColumnChangeShape],
    dialect: Any,
    table: Any,
    first: bool,
    after: Optional[str],
    td: Any,
) -> Any:
    if shape is None or shape.new_declaration is None:
        return None
    type_only = not first and after is None and _only_type_changed(td, shape.name)
    if type_only and _supports(dialect, "supports_alter_column_type"):
        # The standard node changes only the type.  Prefer it where it is
        # renderable: repeating an unchanged NOT NULL in a full-definition
        # MODIFY is not idempotent on every engine (Oracle rejects it with
        # ORA-01442), while a type-only clause cannot.
        return AlterTableStatement(
            dialect,
            table,
            AlterColumnAction(
                dialect,
                shape.name,
                ColumnAlterOperation.SET_DATA_TYPE,
                new_value=shape.new_declaration.data_type,
            ),
        )
    if _supports(dialect, "supports_modify_column"):
        return AlterTableStatement(
            dialect,
            table,
            ModifyColumnAction(dialect, shape.new_declaration, first=first, after_column=after),
        )
    return None


def _only_type_changed(td: Any, name: Optional[str]) -> bool:
    """Whether the declaration diff for *name* is the SQL type and nothing else."""
    from ..backend.schema.differ import ColumnChangeKind

    for change in td.column_diffs:
        if change.column_name != name or change.kind is not ColumnChangeKind.MODIFY:
            continue
        old, new = change.old, change.new
        if old is None or new is None:
            return False
        old_signature = old.signature()
        new_signature = new.signature()
        # The first two entries are the Python type and the declared type; every
        # entry after them is a non-type fact (constraints, attributes, comment,
        # identity, column options).
        return (
            old_signature[:2] != new_signature[:2]
            and old_signature[2:] == new_signature[2:]
        )
    return False


def _column_shape(
    request: AlterTableRequest, target: Optional[str], operation: TableObjectOperation
) -> Optional[ColumnChangeShape]:
    for shape in request.columns:
        if shape.operation is operation and (
            shape.name == target or shape.new_name == target
        ):
            return shape
    return None


def _rename_shape(
    request: AlterTableRequest, target: Optional[str]
) -> Optional[ColumnChangeShape]:
    for shape in request.columns:
        if shape.operation is TableObjectOperation.RENAME and shape.new_name == target:
            return shape
    return None


def _index_shape(
    request: AlterTableRequest, target: Optional[str], operation: TableObjectOperation
) -> Optional[IndexChangeShape]:
    accepted = {
        TableObjectOperation.DROP: (
            TableObjectOperation.DROP,
            TableObjectOperation.ALTER,
            TableObjectOperation.RENAME,
        ),
        TableObjectOperation.CREATE: (
            TableObjectOperation.CREATE,
            TableObjectOperation.ALTER,
            TableObjectOperation.RENAME,
        ),
    }[operation]
    for shape in request.indexes:
        if shape.operation in accepted and (
            shape.name == target or shape.new_name == target
        ):
            return shape
    return None


def _constraint_shape(
    request: AlterTableRequest, target: Optional[str], operation: TableObjectOperation
) -> Optional[ConstraintChangeShape]:
    accepted = {
        TableObjectOperation.DROP: (
            TableObjectOperation.DROP,
            TableObjectOperation.ALTER,
            TableObjectOperation.RENAME,
        ),
        TableObjectOperation.CREATE: (
            TableObjectOperation.CREATE,
            TableObjectOperation.ALTER,
            TableObjectOperation.RENAME,
        ),
    }[operation]
    shapes = list(request.constraints)
    if request.primary_key is not None:
        shapes.append(request.primary_key)
    for shape in shapes:
        if shape.operation not in accepted:
            continue
        if (
            shape.name == target
            or shape.new_name == target
            or (target is not None and target == shape.kind.value)
        ):
            return shape
    return None


def _comment_shape(
    request: AlterTableRequest, target: Optional[str]
) -> Optional[CommentChangeShape]:
    for shape in request.comments:
        if shape.target is CommentTarget.TABLE and target == "table":
            return shape
        if shape.target is CommentTarget.COLUMN and shape.column == target:
            return shape
    return None


def _coverage_refusals(
    request: AlterTableRequest, answer: Any
) -> List[AlterPlanUnresolved]:
    roles = {step.role for step in answer.steps}
    checks = (
        (
            request.columns,
            {
                AlterStepRole.ADD_COLUMN,
                AlterStepRole.DROP_COLUMN,
                AlterStepRole.RENAME_COLUMN,
                AlterStepRole.MODIFY_COLUMN,
                AlterStepRole.REORDER_COLUMN,
            },
            "columns",
        ),
        (
            request.indexes,
            {AlterStepRole.ADD_INDEX, AlterStepRole.DROP_INDEX},
            "indexes",
        ),
        (
            request.constraints,
            {AlterStepRole.ADD_CONSTRAINT, AlterStepRole.DROP_CONSTRAINT},
            "constraints",
        ),
        (
            request.primary_key is not None,
            {AlterStepRole.ADD_CONSTRAINT, AlterStepRole.DROP_CONSTRAINT},
            "primary key",
        ),
        (
            request.comments,
            {AlterStepRole.COMMENT, AlterStepRole.TABLE_OPTIONS},
            "comments",
        ),
        (
            request.table_options,
            {AlterStepRole.TABLE_OPTIONS},
            "table options",
        ),
    )
    refusals: List[AlterPlanUnresolved] = []
    for present, expected, label in checks:
        if present and not (roles & expected):
            refusals.append(
                AlterPlanUnresolved(
                    protocol="suggest_alter_table",
                    state="unsupported",
                    reason=f"the backend planned no step for {label}",
                )
            )
    return refusals


def answer_refusal(answer: Any) -> AlterPlanUnresolved:
    """The plan entry for a suggestion that refused the whole request."""
    reason = getattr(answer, "reason", "") or "the backend declined the ALTER"
    alternatives = tuple(str(item) for item in getattr(answer, "alternatives", ()))
    return AlterPlanUnresolved(
        protocol="suggest_alter_table",
        state="unsupported",
        reason=reason,
        alternatives=alternatives,
        property_reports=tuple(getattr(answer, "property_reports", ())),
    )


def _step_unresolved(step: Any) -> AlterPlanUnresolved:
    return AlterPlanUnresolved(
        protocol="suggest_alter_table",
        state="unsupported",
        reason=(
            f"the backend planned step {step.role.value!r} for "
            f"{step.target!r} but left it without a materialised statement"
        ),
    )


def _supports(dialect: Any, name: str) -> bool:
    probe = getattr(dialect, name, None)
    return bool(probe()) if callable(probe) else False
