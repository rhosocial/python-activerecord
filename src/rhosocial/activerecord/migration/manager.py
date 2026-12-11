# src/rhosocial/activerecord/migration/manager.py
"""The model-bound table migration manager (the ``ActiveQuery`` analogue).

A model *declares*; this manager *operates*.  It reads the declaration off the
model, builds statements and requests, plans create/alter/drop, executes those
plans with the backend's own failure policy, and hosts partition maintenance.

It owns no declaration facts and no schema state, which is what makes a model
without a manager still a valid counterpart: another model's
``alter_table_plan(other)`` reads only ``other``'s declaration, never its
manager.

Obtained from ``Model.migrator()``.  A model may supply its own manager class
through ``__migration_manager_class__``; ``None`` removes the manager, and
``migrator()`` then raises a clear error instead of silently disabling DDL.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence, Tuple

from ..backend.suggestion import (
    chain_advisories,
    dialect_transactional_ddl,
    failure_policy,
)
from ..base.ddl_execution import (
    AsyncTableDDLExecutor,
    TableDDLExecutor,
    TableDDLOperation,
    TableDDLPlan,
    TableDDLResult,
)
from ..base.derivation import _TableDeriver
from ..base.partition import PartitionService, PartitionServiceOutcome

__all__ = [
    "TableMigrationManager",
    "AsyncTableMigrationManager",
    "PartitionOperations",
    "AsyncPartitionOperations",
    "MigrationManagerDisabledError",
    "AlterTableRefusedError",
]


class MigrationManagerDisabledError(RuntimeError):
    """Raised by ``migrator()`` when the model declares no manager."""

    def __init__(self, model: Any) -> None:
        name = getattr(model, "__name__", type(model).__name__)
        super().__init__(
            f"{name} declares no migration manager "
            f"(__migration_manager_class__ is None). It still works as a "
            f"declaration counterpart for another model's alter_table_plan()."
        )


class AlterTableRefusedError(RuntimeError):
    """The alter chain carries a decision point the backend did not resolve."""

    def __init__(self, model: Any, entries: Sequence[Any]) -> None:
        self.entries = tuple(entries)
        details = "; ".join(
            f"{entry.protocol}: {entry.state}" + (f" ({entry.reason})" if entry.reason else "")
            for entry in self.entries
        )
        super().__init__(
            f"alter of table {model.table_name()!r} cannot be executed: "
            f"unresolved decision point(s): {details}"
        )


class _TableMigrationManagerBase:
    """Planning and statement building, shared by the sync and async managers."""

    def __init__(
        self,
        model: Any,
        backend: Any = None,
        *,
        dialect: Any = None,
    ) -> None:
        self.model = model
        self._backend = backend
        self._dialect = dialect

    # -- resolution --------------------------------------------------------

    def _configured_backend(self) -> Any:
        """The model's configured backend, or ``None`` when it has none."""
        from ..backend.errors import DatabaseError

        try:
            return self.model.backend()
        except DatabaseError:
            return None

    @property
    def dialect(self) -> Any:
        """The dialect to plan against; a backend supplies it when not given."""
        if self._dialect is not None:
            return self._dialect
        backend = self._backend if self._backend is not None else self._configured_backend()
        if backend is None:
            raise RuntimeError(
                f"{getattr(self.model, '__name__', self.model)} has no backend "
                f"configured; call configure(...), or pass backend=/dialect= "
                f"to migrator()"
            )
        return backend.dialect

    @property
    def backend(self) -> Any:
        """The backend to execute against."""
        backend = self._backend if self._backend is not None else self._configured_backend()
        if backend is None:
            raise RuntimeError(
                f"{getattr(self.model, '__name__', self.model)} has no backend "
                f"configured; call configure(...) or pass backend= to migrator()"
            )
        return backend

    def _deriver(self) -> _TableDeriver:
        return _TableDeriver(self.model, self.dialect)

    # -- material ----------------------------------------------------------

    def column_definitions(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        include_comments: bool = False,
    ) -> Tuple[Any, ...]:
        """The typed column definitions the declaration renders as."""
        return self._deriver().column_definitions(
            column_order=column_order, include_comments=include_comments
        )

    def create_request(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        if_not_exists: bool = False,
    ) -> Any:
        """The facts-only CREATE request the backend suggestion answers."""
        return self._deriver().create_request(
            column_order=column_order, if_not_exists=if_not_exists
        )

    # -- single statements -------------------------------------------------

    def create_statement(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        include_indexes: bool = False,
        include_comments: bool = False,
        include_foreign_keys: bool = True,
        if_not_exists: bool = False,
    ) -> Any:
        """The single CREATE TABLE expression, without its chain."""
        return self._deriver().create_statement(
            column_order=column_order,
            include_indexes=include_indexes,
            include_comments=include_comments,
            include_foreign_keys=include_foreign_keys,
            if_not_exists=if_not_exists,
        )

    def create_index_statements(self) -> Tuple[Any, ...]:
        return self._deriver().create_index_statements()

    def comment_statements(self) -> Tuple[Any, ...]:
        return self._deriver().comment_statements()

    def drop_statement(
        self,
        *,
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> Any:
        """The single DROP TABLE expression, without dependent objects."""
        return self._deriver().drop_statement(
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )

    def drop_index_statements(self, *, if_exists: bool = False) -> Tuple[Any, ...]:
        return self._deriver().drop_index_statements(if_exists=if_exists)

    # -- plans -------------------------------------------------------------

    def create_table_plan(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
    ) -> TableDDLPlan:
        """The ordered CREATE chain, with the backend's failure policy."""
        return self._deriver().create_plan(
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        )

    def create_table_statements(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
    ) -> Tuple[Any, ...]:
        return self.create_table_plan(
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        ).statements

    def drop_table_plan(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> TableDDLPlan:
        """The ordered DROP chain, with the backend's failure policy."""
        return self._deriver().drop_plan(
            inbound_foreign_keys=tuple(inbound_foreign_keys or ()),
            owned_sequences=tuple(owned_sequences or ()),
            external_sequences=tuple(external_sequences or ()),
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )

    def drop_table_statements(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> Tuple[Any, ...]:
        return self.drop_table_plan(
            inbound_foreign_keys=inbound_foreign_keys,
            owned_sequences=owned_sequences,
            external_sequences=external_sequences,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        ).statements

    def alter_table_plan(self, old_model: Any) -> Any:
        """Plan the transformation from *old_model* to this manager's model.

        The manager's model is the target (new) state; the argument is the
        source (old) state.  The returned ``ChangePlan`` carries the
        single-action statements plus the unresolved decision points; call
        ``alter_table()`` to resolve and execute, or inspect ``suggestion_points``
        to choose a different route.
        """
        from .schema_change import plan_changes

        if old_model.table_name() != self.model.table_name():
            raise ValueError(
                f"alter compares two declarations of one table: "
                f"{old_model.table_name()!r} != {self.model.table_name()!r}. "
                f"A table rename is not an ALTER."
            )
        return plan_changes(old_model, self.model, self.dialect)

    def alter_table_ddl_plan(self, old_model: Any) -> TableDDLPlan:
        """The resolved, executable ALTER plan from *old_model* to the model.

        Every decision point is resolved against the dialect first; an
        unresolved point refuses the whole plan rather than applying only the
        single-action half.
        """
        from .schema_change import resolve_suggestions

        plan = self.alter_table_plan(old_model)
        resolution = resolve_suggestions(plan, self.dialect)
        if not resolution.is_complete:
            raise AlterTableRefusedError(self.model, resolution.unresolved)

        statements = tuple(plan.statements)
        transactional = dialect_transactional_ddl(self.dialect)
        return TableDDLPlan(
            operation=TableDDLOperation.ALTER,
            table_name=self.model.table_name(),
            statements=statements,
            transactional_ddl=transactional,
            failure_policy=failure_policy(transactional, len(statements)),
            advisories=chain_advisories(transactional, len(statements)),
        )

    # -- partition maintenance --------------------------------------------

    def partition(self) -> "_PartitionOperationsBase":
        """Partition maintenance bound to this model and manager."""
        return _PartitionOperationsBase(self)

    def _standalone_plan(
        self, operation: TableDDLOperation, statements: Sequence[Any]
    ) -> TableDDLPlan:
        """A plan for statements that are not the table chain itself."""
        statements = tuple(statements or ())
        transactional = dialect_transactional_ddl(self.dialect)
        return TableDDLPlan(
            operation=operation,
            table_name=self.model.table_name(),
            statements=statements,
            transactional_ddl=transactional,
            failure_policy=failure_policy(transactional, len(statements)),
            advisories=chain_advisories(transactional, len(statements)),
        )

    # -- dialect-only decisions (not model-bound) --------------------------

    @staticmethod
    def partition_suggestion_outcome(dialect: Any, request: Any) -> Any:
        return _TableDeriver.partition_suggestion_outcome(dialect, request)

    @staticmethod
    def partition_suggestion_operations(dialect: Any, request: Any) -> Any:
        return _TableDeriver.partition_suggestion_operations(dialect, request)

    @staticmethod
    def integer_auto_increment_parts(dialect: Any, data_type: Any) -> tuple:
        return _TableDeriver.integer_auto_increment_parts(dialect, data_type)


class TableMigrationManager(_TableMigrationManagerBase):
    """Synchronous table migration operations for a model."""

    def create_table(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
        dry_run: bool = False,
    ) -> TableDDLResult:
        """Create the table as the backend's ordered chain."""
        plan = self.create_table_plan(
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        )
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def drop_table(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
        dry_run: bool = False,
    ) -> TableDDLResult:
        """Drop the table as the backend's reverse chain."""
        plan = self.drop_table_plan(
            inbound_foreign_keys=inbound_foreign_keys,
            owned_sequences=owned_sequences,
            external_sequences=external_sequences,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def alter_table(self, old_model: Any, *, dry_run: bool = False) -> TableDDLResult:
        """Transform the table from *old_model*'s declaration to this model's."""
        plan = self.alter_table_ddl_plan(old_model)
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def create_indexes(self, *, dry_run: bool = False) -> TableDDLResult:
        """Create the model's standalone indexes."""
        plan = self._standalone_plan(TableDDLOperation.CREATE, self.create_index_statements())
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def drop_indexes(self, *, if_exists: bool = False, dry_run: bool = False) -> TableDDLResult:
        """Drop the model's standalone indexes."""
        plan = self._standalone_plan(
            TableDDLOperation.DROP, self.drop_index_statements(if_exists=if_exists)
        )
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def add_comments(self, *, dry_run: bool = False) -> TableDDLResult:
        """Apply the model's standalone comments."""
        plan = self._standalone_plan(TableDDLOperation.ALTER, self.comment_statements())
        return TableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def partition(self) -> "PartitionOperations":
        return PartitionOperations(self)


class AsyncTableMigrationManager(_TableMigrationManagerBase):
    """Asynchronous table migration operations for a model."""

    async def create_table(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
        dry_run: bool = False,
    ) -> TableDDLResult:
        """Create the table asynchronously, as the backend's ordered chain."""
        plan = self.create_table_plan(
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        )
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    async def drop_table(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
        dry_run: bool = False,
    ) -> TableDDLResult:
        """Drop the table asynchronously, as the backend's reverse chain."""
        plan = self.drop_table_plan(
            inbound_foreign_keys=inbound_foreign_keys,
            owned_sequences=owned_sequences,
            external_sequences=external_sequences,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    async def alter_table(self, old_model: Any, *, dry_run: bool = False) -> TableDDLResult:
        """Transform the table asynchronously, from *old_model* to this model."""
        plan = self.alter_table_ddl_plan(old_model)
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    async def create_indexes(self, *, dry_run: bool = False) -> TableDDLResult:
        """Create the model's standalone indexes asynchronously."""
        plan = self._standalone_plan(TableDDLOperation.CREATE, self.create_index_statements())
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    async def drop_indexes(
        self, *, if_exists: bool = False, dry_run: bool = False
    ) -> TableDDLResult:
        """Drop the model's standalone indexes asynchronously."""
        plan = self._standalone_plan(
            TableDDLOperation.DROP, self.drop_index_statements(if_exists=if_exists)
        )
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    async def add_comments(self, *, dry_run: bool = False) -> TableDDLResult:
        """Apply the model's standalone comments asynchronously."""
        plan = self._standalone_plan(TableDDLOperation.ALTER, self.comment_statements())
        return await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=dry_run)

    def partition(self) -> "AsyncPartitionOperations":
        return AsyncPartitionOperations(self)


class _PartitionOperationsBase:
    """Partition maintenance planning for one model."""

    def __init__(self, manager: _TableMigrationManagerBase) -> None:
        self.manager = manager

    @property
    def model(self) -> Any:
        return self.manager.model

    @property
    def dialect(self) -> Any:
        return self.manager.dialect

    def capability(self) -> Any:
        return PartitionService.capability(self.dialect)

    def build(self) -> PartitionServiceOutcome:
        """Resolve the CREATE-time partition build for this model."""
        return PartitionService.build(self.model, self.dialect)

    def resolve(self, request: Any) -> PartitionServiceOutcome:
        return PartitionService.resolve(self.dialect, request)

    def table_drop(self) -> PartitionServiceOutcome:
        return PartitionService.table_drop(self.model, self.dialect, backend=self.manager.backend)

    def scheme_change(self, point: Any) -> PartitionServiceOutcome:
        return PartitionService.scheme_change(self.dialect, point)

    def _plan(self, outcome: Any) -> TableDDLPlan:
        statements = tuple(outcome.operations or ())
        transactional = dialect_transactional_ddl(self.dialect)
        return TableDDLPlan(
            operation=TableDDLOperation.ALTER,
            table_name=self.model.table_name(),
            statements=statements,
            transactional_ddl=transactional,
            failure_policy=failure_policy(transactional, len(statements)),
            advisories=chain_advisories(transactional, len(statements)),
        )

    def _guard(self, outcome: Any, authorized_destructive: bool) -> None:
        if authorized_destructive:
            return
        from ..backend.dialect.base import default_change_chain_refusals

        statements = tuple(outcome.operations or ())
        refusals = default_change_chain_refusals(statements)
        if refusals:
            raise ValueError(
                "; ".join(refusals) + "; pass authorized_destructive=True to allow it."
            )


class PartitionOperations(_PartitionOperationsBase):
    """Synchronous partition maintenance for one model."""

    def apply(
        self,
        outcome: Any,
        *,
        dry_run: bool = False,
        authorized_destructive: bool = False,
    ) -> TableDDLResult:
        """Apply the statements a partition outcome carries."""
        self._guard(outcome, authorized_destructive)
        return TableDDLExecutor(self.manager.backend).execute(self._plan(outcome), dry_run=dry_run)


class AsyncPartitionOperations(_PartitionOperationsBase):
    """Asynchronous partition maintenance for one model."""

    async def apply(
        self,
        outcome: Any,
        *,
        dry_run: bool = False,
        authorized_destructive: bool = False,
    ) -> TableDDLResult:
        """Apply asynchronously the statements a partition outcome carries."""
        self._guard(outcome, authorized_destructive)
        return await AsyncTableDDLExecutor(self.manager.backend).execute(
            self._plan(outcome), dry_run=dry_run
        )
