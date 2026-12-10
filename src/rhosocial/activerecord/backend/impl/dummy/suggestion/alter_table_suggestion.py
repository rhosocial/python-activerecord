# src/rhosocial/activerecord/backend/impl/dummy/suggestion/alter_table_suggestion.py
"""Dummy's ALTER TABLE reference plan.

The dummy dialect is the contract benchmark: it answers every object kind with
*planned* steps (``statement=None``) so a consumer test can exercise ordering,
required-data flags and the property reports without rendering SQL.  A backend
that can materialise an action supplies the statement on its own step; the
reference deliberately does not, because the Dummy dialect must not invent a
backend route it does not have.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....expression.objects import Table
from ....suggestion import (
    AlterStep,
    AlterStepRole,
    AlterTableSuggestion,
    ChangePointFallback,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableObjectOperation,
    chain_advisories,
    failure_policy,
    suggestion_property_reports,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....suggestion import AlterTableRequest

__all__ = ["DummyAlterTableSuggestionMixin"]


class DummyAlterTableSuggestionMixin:
    """A dialect-neutral, statement-free ALTER plan for contract tests."""

    def suggest_alter_table(self, request: "AlterTableRequest") -> AlterTableSuggestion:
        if not isinstance(request.table, Table):
            return AlterTableSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                reason="ALTER TABLE needs an expression Table reference",
            )

        sequence_create = []
        drops = []
        changes = []
        additions = []
        sequence_drop = []
        comments = []
        options = []
        partition = []
        rename = []

        for column in request.columns:
            if column.operation is TableObjectOperation.DROP:
                drops.append(AlterStep(AlterStepRole.DROP_COLUMN, target=column.name))
            elif column.operation is TableObjectOperation.RENAME:
                changes.append(
                    AlterStep(AlterStepRole.RENAME_COLUMN, target=column.new_name)
                )
            elif column.operation is TableObjectOperation.CREATE:
                additions.append(
                    AlterStep(AlterStepRole.ADD_COLUMN, target=column.name)
                )
            elif column.operation is TableObjectOperation.REORDER:
                changes.append(
                    AlterStep(AlterStepRole.REORDER_COLUMN, target=column.name)
                )
            else:
                changes.append(
                    AlterStep(AlterStepRole.MODIFY_COLUMN, target=column.name)
                )

        for index in request.indexes:
            if index.operation is TableObjectOperation.DROP:
                drops.append(AlterStep(AlterStepRole.DROP_INDEX, target=index.name))
            elif index.operation is TableObjectOperation.CREATE:
                additions.append(AlterStep(AlterStepRole.ADD_INDEX, target=index.name))
            else:
                # Same-name redeclaration: the portable route is drop + create.
                drops.append(AlterStep(AlterStepRole.DROP_INDEX, target=index.name))
                additions.append(
                    AlterStep(
                        AlterStepRole.ADD_INDEX, target=index.new_name or index.name
                    )
                )

        for constraint in request.constraints:
            target = constraint.name or str(constraint.kind)
            if constraint.operation is TableObjectOperation.DROP:
                drops.append(AlterStep(AlterStepRole.DROP_CONSTRAINT, target=target))
            elif constraint.operation is TableObjectOperation.CREATE:
                additions.append(AlterStep(AlterStepRole.ADD_CONSTRAINT, target=target))
            else:
                drops.append(AlterStep(AlterStepRole.DROP_CONSTRAINT, target=target))
                additions.append(
                    AlterStep(
                        AlterStepRole.ADD_CONSTRAINT,
                        target=constraint.new_name or target,
                    )
                )

        if request.primary_key is not None:
            target = request.primary_key.name or str(request.primary_key.kind)
            drops.append(AlterStep(AlterStepRole.DROP_CONSTRAINT, target=target))
            additions.append(AlterStep(AlterStepRole.ADD_CONSTRAINT, target=target))

        for comment in request.comments:
            target = comment.column or "table"
            comments.append(AlterStep(AlterStepRole.COMMENT, target=target))

        for sequence in request.sequences:
            target = sequence.new_name or sequence.name
            if sequence.operation is TableObjectOperation.CREATE:
                sequence_create.append(
                    AlterStep(AlterStepRole.SEQUENCE_CREATE, target=target)
                )
            elif sequence.operation is TableObjectOperation.DROP:
                sequence_drop.append(
                    AlterStep(AlterStepRole.SEQUENCE_DROP, target=target)
                )
            else:
                sequence_drop.append(
                    AlterStep(AlterStepRole.SEQUENCE_DROP, target=target)
                )
                sequence_create.append(
                    AlterStep(AlterStepRole.SEQUENCE_CREATE, target=target)
                )

        if request.table_options is not None:
            options.append(
                AlterStep(AlterStepRole.TABLE_OPTIONS, target="table_options")
            )
        if request.partition is not None:
            partition.append(
                AlterStep(AlterStepRole.PARTITION_CHANGE, target="partition")
            )
        if request.rename:
            rename.append(AlterStep(AlterStepRole.RENAME_TABLE, target=request.rename))

        steps = tuple(
            sequence_create
            + drops
            + changes
            + additions
            + comments
            + options
            + partition
            + sequence_drop
            + rename
        )
        requires_data = (
            any(
                column.needs_backfill or column.data_change
                for column in request.columns
            )
            or request.partition is not None
        )
        transactional = self.supports_transactional_ddl()
        honoured = tuple(item.value for item in request.requested)
        return AlterTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSORBED,
            steps=steps,
            ordered=True,
            failure_policy=failure_policy(transactional, len(steps) or 1),
            advisories=chain_advisories(transactional, len(steps) or 1),
            property_reports=suggestion_property_reports(honoured, honoured),
            requires_data=requires_data,
        )
