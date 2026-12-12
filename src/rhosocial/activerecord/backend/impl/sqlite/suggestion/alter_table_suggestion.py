# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/alter_table_suggestion.py
"""SQLite's ALTER TABLE plan: rename/add/drop in place, rebuild for the rest.

SQLite can rename a table, rename a column, add a column and drop a column
(3.35+), and create or drop an index.  It cannot change a column's type or
constraints in place, add a constraint after creation, or store comments,
table options, sequences or native partitions.  The first group answers with
ordered steps; the second answers with the engine's rebuild route (a
``TableRebuildPlan`` whose copy half is a placeholder), and the third is an
explicit ``MIGRATION`` refusal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from ....expression.objects import Index, Table
from ....suggestion import (
    AlterStep,
    AlterStepRole,
    AlterTableSuggestion,
    ChangePointFallback,
    DataMovePlan,
    DataMoveRole,
    DataMoveStep,
    IndexShape,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableObjectOperation,
    TableRebuildPlan,
    chain_advisories,
    create_index_statements,
    dialect_transactional_ddl,
    failure_policy,
    suggestion_property_reports,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion import AlterTableRequest

__all__ = ["SQLiteAlterTableSuggestionMixin"]


class SQLiteAlterTableSuggestionMixin:
    """Answer SQLite's in-place actions, or the route the engine needs instead."""

    def suggest_alter_table(self, request: "AlterTableRequest") -> AlterTableSuggestion:
        if not isinstance(request.table, Table):
            return AlterTableSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                reason="ALTER TABLE needs an expression Table reference",
            )

        from ....expression.statements import (
            AddColumnAction,
            AlterTableStatement,
            DropColumnAction,
            DropIndexStatement,
            IndexDefinition,
            RenameColumnAction,
            RenameTableAction,
        )

        table = request.table
        rebuild_reasons: List[str] = []
        migration_reasons: List[str] = []
        drop_indexes: List[AlterStep] = []
        drop_columns: List[AlterStep] = []
        rename_columns: List[AlterStep] = []
        add_columns: List[AlterStep] = []
        add_indexes: List[AlterStep] = []
        rename_table: List[AlterStep] = []

        if request.primary_key is not None:
            rebuild_reasons.append("the primary key changed")
        for constraint in request.constraints:
            rebuild_reasons.append(f"constraint {constraint.name or constraint.kind} changed")
        if request.comments:
            migration_reasons.append("SQLite stores no comments")
        if request.table_options is not None:
            migration_reasons.append("SQLite has no ALTER TABLE table options")
        if request.sequences:
            migration_reasons.append("SQLite has no sequence objects")
        if request.partition is not None:
            migration_reasons.append("SQLite has no native table partitioning")

        for column in request.columns:
            if (
                column.operation
                in (
                    TableObjectOperation.ALTER,
                    TableObjectOperation.REORDER,
                )
                or column.needs_backfill
                or column.data_change
            ):
                rebuild_reasons.append(f"column {column.name} cannot change in place")
                continue
            if column.operation is TableObjectOperation.DROP:
                drop_columns.append(
                    AlterStep(
                        AlterStepRole.DROP_COLUMN,
                        AlterTableStatement(self, table, DropColumnAction(self, column.name)),
                        target=column.name,
                    )
                )
            elif column.operation is TableObjectOperation.RENAME:
                rename_columns.append(
                    AlterStep(
                        AlterStepRole.RENAME_COLUMN,
                        AlterTableStatement(
                            self,
                            table,
                            RenameColumnAction(
                                self,
                                old_name=column.name,
                                new_name=column.new_name,
                            ),
                        ),
                        target=column.new_name,
                    )
                )
            else:
                statement = None
                if column.new_declaration is not None:
                    statement = AlterTableStatement(
                        self,
                        table,
                        AddColumnAction(self, column.new_declaration),
                    )
                add_columns.append(
                    AlterStep(
                        AlterStepRole.ADD_COLUMN,
                        statement,
                        target=column.name,
                    )
                )

        for index in request.indexes:
            if index.operation is TableObjectOperation.DROP:
                drop_indexes.append(
                    AlterStep(
                        AlterStepRole.DROP_INDEX,
                        DropIndexStatement(
                            self,
                            index=Index(self, index.name),
                            table=table,
                        ),
                        target=index.name,
                    )
                )
                continue
            declaration = index.declaration
            if index.operation in (
                TableObjectOperation.ALTER,
                TableObjectOperation.RENAME,
            ):
                drop_indexes.append(
                    AlterStep(
                        AlterStepRole.DROP_INDEX,
                        DropIndexStatement(
                            self,
                            index=Index(self, index.name),
                            table=table,
                        ),
                        target=index.name,
                    )
                )
            statement = None
            if isinstance(declaration, IndexDefinition):
                shape = IndexShape(name=declaration.name, declaration=declaration)
                built = create_index_statements(self, table, (shape,))
                statement = built[0] if built else None
            add_indexes.append(
                AlterStep(
                    AlterStepRole.ADD_INDEX,
                    statement,
                    target=index.new_name or index.name,
                )
            )

        if request.rename:
            rename_table.append(
                AlterStep(
                    AlterStepRole.RENAME_TABLE,
                    AlterTableStatement(
                        self,
                        table,
                        RenameTableAction(self, table.name, request.rename),
                    ),
                    target=request.rename,
                )
            )

        if rebuild_reasons or migration_reasons:
            alternatives = []
            if rebuild_reasons:
                alternatives.append(ChangePointFallback.REBUILD)
            if migration_reasons:
                alternatives.append(ChangePointFallback.MIGRATION)
            reason = "; ".join(rebuild_reasons + migration_reasons)
            rebuild = None
            if rebuild_reasons:
                rebuild = TableRebuildPlan(
                    steps=(
                        AlterStep(
                            AlterStepRole.REBUILD,
                            target=f"{table.name}_rebuild",
                        ),
                    ),
                    source=table.name,
                    target=f"{table.name}_rebuild",
                    data_copy=True,
                    data=DataMovePlan(
                        steps=(DataMoveStep(DataMoveRole.COPY, target=table.name),),
                        reason="the target rows are copied from the old table",
                    ),
                    reason=reason,
                )
            return AlterTableSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=tuple(alternatives),
                reason=reason,
                rebuild=rebuild,
                requires_data=bool(rebuild_reasons),
            )

        steps = tuple(
            drop_indexes + drop_columns + rename_columns + add_columns + add_indexes + rename_table
        )
        transactional = dialect_transactional_ddl(self)
        honoured = tuple(item.value for item in request.requested)
        payload = tuple(step.statement for step in steps if step.statement is not None)
        if len(payload) != len(steps):
            return AlterTableSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(ChangePointFallback.REBUILD,),
                reason="some planned steps have no expression payload; use the rebuild route",
            )
        return AlterTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            steps=steps,
            statements=payload,
            ordered=True,
            failure_policy=failure_policy(transactional, len(steps) or 1),
            advisories=chain_advisories(transactional, len(steps) or 1),
            property_reports=suggestion_property_reports(honoured, honoured),
        )
