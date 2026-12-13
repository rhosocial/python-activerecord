# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/table_reshape_suggestion.py
"""SQLite's table-reshape plan: shadow create, batched copy, transactional swap.

SQLite has no native structural rewrite and no partitions.  A reshape therefore
creates a staging table from the caller's full CREATE TABLE declaration, copies
the rows in ``INSERT ... SELECT`` batches the ActiveRecord layer builds, and
renames the tables inside one transaction.  The rename chain is a sequence of
``ALTER TABLE ... RENAME TO`` statements, atomic because SQLite's DDL is
transactional.  Online copy is refused rather than advertised: there is no
change-capture stream to keep writers running during the copy.
"""

from __future__ import annotations

from typing import List

from ....expression import BaseExpression
from ....expression.objects import Table
from ....expression.statements import (
    AlterTableStatement,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
    RenameTableAction,
    TablePrimaryKeyConstraint,
)
from ....suggestion import (
    ChangePointFallback,
    DataCopyRequest,
    DataCopyRoute,
    DataCopySuggestion,
    DependentsPolicy,
    IdentityPolicy,
    ReshapeMode,
    ReshapeRoute,
    ReshapeStep,
    ReshapeStepRole,
    ReshapeStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    SwapStrategy,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapRequest,
    TableSwapSuggestion,
    dialect_transactional_ddl,
    suggestion_property_reports,
)

__all__ = ["SQLiteTableReshapeSuggestionMixin"]


class SQLiteTableReshapeSuggestionMixin:
    """Answer reshape, swap and copy for SQLite's transactional shadow route."""

    def suggest_table_swap(self, request: TableSwapRequest) -> TableSwapSuggestion:
        if not self.supports_rename_table():
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="this SQLite build cannot rename a table",
                alternatives=(ChangePointFallback.MIGRATION,),
            )
        final_name = request.resolved_final_name
        if final_name == request.staging_name:
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="the staging and final names must differ",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
            )

        transactional = dialect_transactional_ddl(self)
        if request.table is None:
            staging = Table(self, request.staging_name)
            target = Table(self, final_name)
            statement = AlterTableStatement(
                self,
                staging,
                RenameTableAction(self, request.staging_name, final_name),
            )
            rollback = AlterTableStatement(
                self,
                target,
                RenameTableAction(self, final_name, request.staging_name),
            )
            step = ReshapeStep(ReshapeStepRole.SWAP_AFTER, statement, target=final_name)
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                strategy=SwapStrategy.TRANSACTIONAL_RENAMES,
                atomic=transactional,
                window="0" if transactional else "the rename is not reversible",
                steps=(step,),
                statements=(statement,),
                rollback_statements=(rollback,),
            )

        table = request.table
        backup = Table(self, request.backup_name, schema_name=getattr(table, "schema_name", None))
        staging = Table(self, request.staging_name, schema_name=getattr(table, "schema_name", None))
        if request.backup_name in (request.staging_name, table.name):
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="staging, backup and the old table must all have distinct names",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
            )
        to_backup = AlterTableStatement(
            self,
            table,
            RenameTableAction(self, table.name, request.backup_name),
        )
        to_final = AlterTableStatement(
            self,
            staging,
            RenameTableAction(self, request.staging_name, table.name),
        )
        back_to_staging = AlterTableStatement(
            self,
            table,
            RenameTableAction(self, table.name, request.staging_name),
        )
        backup_to_old = AlterTableStatement(
            self,
            backup,
            RenameTableAction(self, request.backup_name, table.name),
        )
        before = ReshapeStep(ReshapeStepRole.SWAP_BEFORE, to_backup, target=request.backup_name)
        after = ReshapeStep(ReshapeStepRole.SWAP_AFTER, to_final, target=table.name)
        return TableSwapSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=SwapStrategy.TRANSACTIONAL_RENAMES,
            atomic=transactional,
            window="0" if transactional else "the two renames are not one transaction",
            steps=(before, after),
            statements=(to_backup, to_final),
            rollback_statements=(back_to_staging, backup_to_old),
        )

    def suggest_data_copy(self, request: DataCopyRequest) -> DataCopySuggestion:
        if not isinstance(request.source, Table) or not isinstance(request.target, Table):
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason="a copy needs expression Table references on both sides",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        if request.online:
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason=(
                    "SQLite has no change-capture stream to keep a table writable "
                    "while its rows are copied"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.MIGRATION,
                ),
            )
        if request.target_partition is not None:
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason="SQLite has no partition to exchange or attach",
                alternatives=(ChangePointFallback.MIGRATION,),
            )
        if not request.chunk_key:
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason=(
                    "an INSERT ... SELECT copy needs a chunk key; the caller supplies "
                    "one that identifies each batch"
                ),
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
            )
        return DataCopySuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            route=DataCopyRoute.INSERT_SELECT,
            chunk_key=request.chunk_key,
            batch_limit=request.batch_size,
            order_key=request.order_key or request.chunk_key,
            identity_policy=(
                IdentityPolicy.PRESERVE
                if request.preserve_identity
                else IdentityPolicy.RESET
            ),
            requires_quiesce=True,
            requires_data=True,
        )

    def suggest_table_reshape(self, request: TableReshapeRequest) -> TableReshapeSuggestion:
        route = (
            ReshapeRoute.SHADOW
            if request.mode is ReshapeMode.RESHAPE
            else ReshapeRoute.SPLIT_MERGE
        )
        requested = tuple(str(item) for item in request.requested)

        if not all(isinstance(item, Table) for item in request.sources) or not all(
            isinstance(item, Table) for item in request.targets
        ):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a reshape needs expression Table references for sources and targets",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.strategy is ReshapeStrategy.NATIVE:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=ReshapeRoute.NATIVE,
                reason=(
                    "SQLite has no native structural rewrite; a shadow rebuild is "
                    "the executable route"
                ),
                alternatives=(
                    ChangePointFallback.REBUILD,
                    ChangePointFallback.MIGRATION,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the native route was not taken" for name in requested},
                ),
            )
        if request.online:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason=(
                    "SQLite cannot keep a table writable while a shadow copy runs "
                    "without a change-capture stream"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.MIGRATION,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the online route was not taken" for name in requested},
                ),
            )
        if request.dependents:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                dependents_policy=DependentsPolicy.BLOCK,
                reason=(
                    "dependent objects were named but no view or trigger rebuild "
                    "statement was supplied; SQLite's rename does not recreate them"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.SEPARATE_STATEMENT,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    ("dependents",),
                    {name: "the reshape was blocked by the dependents policy" for name in requested},
                ),
            )
        if not request.staging_names or len(request.staging_names) != len(request.targets):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="the shadow route needs one staging name per target",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if not request.backup_names or len(request.backup_names) != len(request.sources):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="the shadow route needs one backup name per source",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.mode is ReshapeMode.SPLIT and not request.split_rules:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a split needs the per-target split rules that select each target's rows",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.mode is ReshapeMode.MERGE and not request.merge_rules:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a merge needs the per-source merge rules that map each source's rows",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if len(request.target_declarations) != len(request.targets):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a SQLite shadow table needs a full CREATE TABLE declaration per target",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        for declaration in request.target_declarations:
            if not isinstance(declaration, CreateTableStatement):
                return TableReshapeSuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    mode=request.mode,
                    route=route,
                    reason=(
                        "the target declaration must be a CreateTableStatement expression "
                        "so the staging table can be created exactly"
                    ),
                    alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                    property_reports=suggestion_property_reports(requested, ()),
                )

        chunk_keys: List[tuple] = []
        for declaration in request.target_declarations:
            key: tuple = ()
            for column in declaration.columns:
                for constraint in getattr(column, "constraints", ()):
                    if isinstance(getattr(constraint, "branch", None), ColumnPrimaryKeyConstraint):
                        key = (column.name,)
                        break
                if key:
                    break
            if not key:
                for constraint in declaration.table_constraints:
                    branch = getattr(constraint, "branch", None)
                    if isinstance(branch, TablePrimaryKeyConstraint):
                        key = tuple(branch.columns)
                        break
            chunk_keys.append(key)
        if any(not key for key in chunk_keys):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason=(
                    "an INSERT ... SELECT copy needs a declared primary key to use as the "
                    "chunk key; supply the target declaration with a primary key"
                ),
                alternatives=(
                    ChangePointFallback.SUPPLY_DECLARATION,
                    ChangePointFallback.SUPPLY_FIELD,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the copy route has no chunk key" for name in requested},
                ),
            )

        staging_tables: List[Table] = []
        create_steps: List[ReshapeStep] = []
        create_statements: List[CreateTableStatement] = []
        for position, target in enumerate(request.targets):
            staging = Table(
                self,
                request.staging_names[position],
                schema_name=getattr(target, "schema_name", None),
            )
            staging_tables.append(staging)
            declaration = request.target_declarations[position]
            statement = CreateTableStatement(
                self,
                staging,
                declaration.columns,
                indexes=declaration.indexes,
                table_constraints=declaration.table_constraints,
                temporary=declaration.temporary,
                if_not_exists=False,
                inherits=declaration.inherits,
                tablespace=declaration.tablespace,
                storage_options=declaration.storage_options,
                partition=declaration.partition,
                table_options=declaration.table_options,
            )
            create_steps.append(
                ReshapeStep(ReshapeStepRole.CREATE_STAGING, statement, target=staging.name)
            )
            create_statements.append(statement)

        copies: List[DataCopySuggestion] = []
        if request.mode is ReshapeMode.MERGE:
            for position in range(len(request.sources)):
                copies.append(
                    DataCopySuggestion(
                        status=SuggestionAnswerStatus.SATISFIED,
                        state=SuggestionValueState.VALUED,
                        route=DataCopyRoute.INSERT_SELECT,
                        chunk_key=chunk_keys[0],
                        order_key=chunk_keys[0],
                        source_filter=(
                            request.merge_rules[position]
                            if request.merge_rules
                            and isinstance(
                                request.merge_rules[position], BaseExpression
                            )
                            else None
                        ),
                        identity_policy=IdentityPolicy.PRESERVE,
                        requires_quiesce=True,
                        requires_data=True,
                    )
                )
        else:
            for position in range(len(request.targets)):
                copies.append(
                    DataCopySuggestion(
                        status=SuggestionAnswerStatus.SATISFIED,
                        state=SuggestionValueState.VALUED,
                        route=DataCopyRoute.INSERT_SELECT,
                        chunk_key=chunk_keys[position],
                        order_key=chunk_keys[position],
                        source_filter=(
                            request.split_rules[position]
                            if request.mode is ReshapeMode.SPLIT
                            and request.split_rules
                            and isinstance(
                                request.split_rules[position], BaseExpression
                            )
                            else None
                        ),
                        identity_policy=IdentityPolicy.PRESERVE,
                        requires_quiesce=True,
                        requires_data=True,
                    )
                )

        swaps: List[TableSwapSuggestion] = []
        swap_steps: List[ReshapeStep] = []
        swap_statements: List[AlterTableStatement] = []
        swap_rollbacks: List[tuple] = []
        if request.mode is ReshapeMode.SPLIT:
            for position, target in enumerate(request.targets):
                staging = staging_tables[position]
                forward: List[AlterTableStatement] = []
                inverse: List[AlterTableStatement] = []
                steps: List[ReshapeStep] = []
                if position == 0:
                    source = request.sources[0]
                    backup = Table(
                        self,
                        request.backup_names[0],
                        schema_name=getattr(source, "schema_name", None),
                    )
                    forward.append(
                        AlterTableStatement(
                            self,
                            source,
                            RenameTableAction(self, source.name, request.backup_names[0]),
                        )
                    )
                    inverse.append(
                        AlterTableStatement(
                            self,
                            backup,
                            RenameTableAction(self, backup.name, source.name),
                        )
                    )
                    steps.append(
                        ReshapeStep(
                            ReshapeStepRole.SWAP_BEFORE,
                            forward[-1],
                            target=backup.name,
                        )
                    )
                forward.append(
                    AlterTableStatement(
                        self,
                        staging,
                        RenameTableAction(self, staging.name, target.name),
                    )
                )
                inverse.append(
                    AlterTableStatement(
                        self,
                        target,
                        RenameTableAction(self, target.name, staging.name),
                    )
                )
                steps.append(
                    ReshapeStep(
                        ReshapeStepRole.SWAP_AFTER,
                        forward[-1],
                        target=target.name,
                    )
                )
                swaps.append(
                    TableSwapSuggestion(
                        status=SuggestionAnswerStatus.SATISFIED,
                        state=SuggestionValueState.VALUED,
                        strategy=SwapStrategy.TRANSACTIONAL_RENAMES,
                        atomic=dialect_transactional_ddl(self),
                        window="0",
                        steps=tuple(steps),
                        statements=tuple(forward),
                        rollback_statements=tuple(reversed(inverse)),
                    )
                )
                swap_steps.extend(steps)
                swap_statements.extend(forward)
                swap_rollbacks.append(tuple(reversed(inverse)))
        else:
            forward = []
            inverse = []
            steps = []
            for position, source in enumerate(request.sources):
                backup = Table(
                    self,
                    request.backup_names[position],
                    schema_name=getattr(source, "schema_name", None),
                )
                forward.append(
                    AlterTableStatement(
                        self,
                        source,
                        RenameTableAction(self, source.name, request.backup_names[position]),
                    )
                )
                inverse.append(
                    AlterTableStatement(
                        self,
                        backup,
                        RenameTableAction(self, backup.name, source.name),
                    )
                )
                steps.append(
                    ReshapeStep(
                        ReshapeStepRole.SWAP_BEFORE,
                        forward[-1],
                        target=backup.name,
                    )
                )
            staging = staging_tables[0]
            target = request.targets[0]
            forward.append(
                AlterTableStatement(
                    self,
                    staging,
                    RenameTableAction(self, staging.name, target.name),
                )
            )
            inverse.append(
                AlterTableStatement(
                    self,
                    target,
                    RenameTableAction(self, target.name, staging.name),
                )
            )
            steps.append(
                ReshapeStep(
                    ReshapeStepRole.SWAP_AFTER,
                    forward[-1],
                    target=target.name,
                )
            )
            rollback = tuple(reversed(inverse))
            swaps.append(
                TableSwapSuggestion(
                    status=SuggestionAnswerStatus.SATISFIED,
                    state=SuggestionValueState.VALUED,
                    strategy=SwapStrategy.TRANSACTIONAL_RENAMES,
                    atomic=dialect_transactional_ddl(self),
                    window="0",
                    steps=tuple(steps),
                    statements=tuple(forward),
                    rollback_statements=rollback,
                )
            )
            swap_steps.extend(steps)
            swap_statements.extend(forward)
            swap_rollbacks.append(rollback)

        rollback_all = [
            statement
            for group in reversed(swap_rollbacks)
            for statement in group
        ]
        steps = tuple(create_steps + swap_steps)
        statements = tuple(create_statements + swap_statements)
        honoured = {"route", "swap", "copy", "identity"}
        return TableReshapeSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            mode=request.mode,
            route=route,
            swaps=tuple(swaps),
            copies=tuple(copies),
            steps=steps,
            statements=statements,
            window="0",
            rollback_statements=tuple(rollback_all),
            requires_quiesce=True,
            requires_data=True,
            dependents_policy=DependentsPolicy.UNKNOWN,
            property_reports=suggestion_property_reports(
                requested,
                honoured,
                {
                    name: "SQLite does not report this property for a shadow reshape"
                    for name in requested
                    if name not in honoured
                },
            ),
        )
