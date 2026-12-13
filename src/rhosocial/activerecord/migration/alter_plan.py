# src/rhosocial/activerecord/migration/alter_plan.py
"""Build the backend ALTER request from two declarations, then take the backend's payload.

The migration layer describes a declaration difference as facts
(``AlterTableRequest`` shapes) and hands it to the backend's own suggestion
contract.  The suggestion is the strategy layer: a satisfying answer carries
the backend's expressions.  This module only collects those expressions; it
never constructs one, never chooses a spelling, and never asks a capability
switch what to render.

A step without an expression payload is not an executable answer and is
reported as unresolved; ``alter_table_ddl_plan`` then refuses the whole chain
instead of applying half of it.  No SQL is rendered here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from ..backend.expression.objects import Table
from ..backend.expression.statements import (
    TableForeignKeyConstraint,
    TablePrimaryKeyConstraint,
    TableUniqueConstraint,
)
from ..backend.suggestion import (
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
    include_comments = True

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
    if old_pk != new_pk and not any(
        shape.kind is ConstraintKind.PRIMARY_KEY for shape in shapes
    ):
        raise UnsupportedAlterRequest(
            "a primary-key change needs a declared table-level constraint and an "
            "explicit migration"
        )
    return shapes, None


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



