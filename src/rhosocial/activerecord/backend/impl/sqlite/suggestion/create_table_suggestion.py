# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/create_table_suggestion.py
"""SQLite's CREATE TABLE declaration suggestion."""

from __future__ import annotations

from ....expression.objects import Table
from ....suggestion import (
    ChangePointFallback,
    ConstraintKind,
    CreateTableRequest,
    CreateTableSuggestion,
    PartitionProperty,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableStepRole,
    chain_advisories,
    comment_statements,
    constraint_step_statements,
    create_index_statements,
    create_table_steps,
    failure_policy,
    generated_key_object,
    has_plan_facts,
    partition_property_reports,
    supplied_properties,
)
from ....suggestion.protocols import GeneratedKeySuggestionSupport

__all__ = ["SQLiteCreateTableSuggestionMixin"]


class SQLiteCreateTableSuggestionMixin:
    """Absorb a table declaration into SQLite's transactional CREATE TABLE."""

    #: SQLite has no ``ALTER TABLE ... ADD CONSTRAINT``, so a foreign key
    #: always travels inside the CREATE TABLE statement.
    defers_foreign_keys = False

    def suggest_create_table(self, request: CreateTableRequest) -> CreateTableSuggestion:
        table = request.table
        supported = isinstance(table, Table) and self.supports_create_table()
        partition_names = {str(item) for item in PartitionProperty}
        reports = partition_property_reports(
            request.requested,
            ((PartitionProperty.TABLE,) if isinstance(table, Table) else ())
            + supplied_properties(request),
            {
                name: (
                    "CREATE TABLE needs an expression Table reference"
                    if str(name) in partition_names
                    else "the requested CREATE TABLE property was not supplied"
                )
                for name in request.requested
            },
        )
        transactional = self.supports_transactional_ddl()
        steps = ()
        layout = None
        generated_key = None
        if supported and has_plan_facts(request):
            layout = self.suggest_create_table_layout()
            generated_key_request = request.generated_key
            if generated_key_request is not None and isinstance(
                self, GeneratedKeySuggestionSupport
            ):
                generated_key = self.suggest_generated_key(generated_key_request)
            comments = request.comments
            indexes = request.indexes
            constraints = request.constraints
            foreign_keys = tuple(
                constraint
                for constraint in constraints
                if constraint.kind is ConstraintKind.FOREIGN_KEY
            )
            # SQLite has no standalone ``COMMENT ON``.  Planning a comment
            # step would hand the consumer DDL the engine cannot spell, so the
            # role is absent from this backend's plan rather than a failing
            # step later.
            comments_supported = self.supports_comment_on()
            steps = create_table_steps(
                inline_index=layout.inline_index,
                inline_comment=layout.inline_comment,
                index_count=len(indexes),
                comment_count=(
                    ((1 if comments.table else 0) + len(comments.columns))
                    if comments_supported
                    else 0
                ),
                foreign_key_count=(len(foreign_keys) if self.defers_foreign_keys else 0),
                generated_key_object=generated_key_object(self, generated_key),
                index_statements=create_index_statements(self, table, indexes),
                comment_statements=(
                    comment_statements(self, table, comments) if comments_supported else ()
                ),
                foreign_key_statements=(
                    constraint_step_statements(self, table, foreign_keys)
                    if self.defers_foreign_keys
                    else ()
                ),
            )
        step_count = len(steps) if steps else 1
        single_table_step = len(steps) == 1 and steps[0].role is TableStepRole.TABLE
        return CreateTableSuggestion(
            status=(
                SuggestionAnswerStatus.SATISFIED if supported else SuggestionAnswerStatus.REFUSED
            ),
            state=SuggestionValueState.ABSORBED if supported else SuggestionValueState.ABSENT,
            inline=supported and (not steps or single_table_step),
            transactional_ddl=transactional,
            property_reports=reports,
            alternatives=(
                ()
                if supported
                else (
                    (ChangePointFallback.SUPPLY_DECLARATION,)
                    if not isinstance(table, Table)
                    else (ChangePointFallback.MIGRATION,)
                )
            ),
            reason=(
                ""
                if supported
                else (
                    "CREATE TABLE needs an expression Table reference"
                    if not isinstance(table, Table)
                    else "this backend cannot create tables"
                )
            ),
            steps=steps,
            failure_policy=failure_policy(transactional, step_count),
            advisories=chain_advisories(transactional, step_count),
            layout=layout,
            generated_key=generated_key,
            partition=request.partition,
        )
