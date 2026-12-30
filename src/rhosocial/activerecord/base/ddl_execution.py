# src/rhosocial/activerecord/base/ddl_execution.py
"""A table's DDL plan, and the executor that applies it honestly.

``create_table`` / ``drop_table`` are not one statement: a table is an object
graph (the sequence behind a generated key, the table, partition children,
indexes, comments, constraints, inbound foreign keys), and each engine orders
that graph its own way.  The backend answers with an ordered plan and a
:class:`FailurePolicy` -- the strongest promise it can actually keep.  This
module carries the backend-neutral plan and executes it with exactly that
promise: an ``ATOMIC`` chain runs inside the backend's transaction, and a chain
that cannot roll back stops at the failure and reports what was already applied.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple

from ..backend.suggestion import (
    FailurePolicy,
    TableAdvisory,
    TableStep,
)

__all__ = [
    "TableDDLOperation",
    "TableDDLPlan",
    "TableDDLResult",
    "TableDDLExecutionError",
    "TableDDLExecutor",
    "AsyncTableDDLExecutor",
]


class TableDDLOperation(str, Enum):
    """Which point of a table's lifecycle a plan covers."""

    __str__ = str.__str__

    CREATE = "create"
    ALTER = "alter"
    DROP = "drop"


@dataclass(frozen=True)
class TableDDLPlan:
    """The ordered statements that create, alter or drop one table.

    ``statements`` are core expressions, one action per statement, in execution
    order.  ``steps`` names each executable statement's role when the plan
    knows it (a sequence prelude, the table, an index, a dependent constraint,
    ...), so a report can say which object a failure belongs to.

    ``transactional_ddl`` and ``failure_policy`` are the backend's answer, not
    a guess: ``ATOMIC`` may only be claimed when DDL joins the surrounding
    transaction; otherwise a multi-step chain is ``STOP_AND_REPORT`` and carries
    the matching :class:`TableAdvisory` warnings.
    """

    operation: TableDDLOperation
    table_name: str
    statements: Tuple[Any, ...] = ()
    steps: Tuple[TableStep, ...] = ()
    transactional_ddl: bool = False
    failure_policy: FailurePolicy = FailurePolicy.SINGLE_STATEMENT
    advisories: Tuple[TableAdvisory, ...] = ()
    inline: bool = False
    alternatives: Tuple[Any, ...] = ()
    reason: str = ""
    property_reports: Tuple[Any, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "operation", TableDDLOperation(self.operation))
        object.__setattr__(self, "failure_policy", FailurePolicy(self.failure_policy))
        statements = tuple(self.statements or ())
        if any(statement is None for statement in statements):
            raise ValueError("a plan must not carry an empty statement")
        object.__setattr__(self, "statements", statements)
        steps = tuple(self.steps or ())
        if steps:
            if len(steps) != len(statements):
                raise ValueError(
                    "steps must name exactly one executable statement each: "
                    f"{len(steps)} step(s) for {len(statements)} statement(s)"
                )
            if any(step.statement is None for step in steps):
                raise ValueError("an executable step must carry its statement")
        object.__setattr__(self, "steps", steps)
        object.__setattr__(
            self,
            "advisories",
            tuple(TableAdvisory(item) for item in self.advisories or ()),
        )
        object.__setattr__(self, "alternatives", tuple(self.alternatives or ()))
        object.__setattr__(self, "property_reports", tuple(self.property_reports or ()))

    @property
    def is_empty(self) -> bool:
        """Whether the plan has nothing to apply."""
        return not self.statements

    @property
    def step_roles(self) -> Tuple[Any, ...]:
        """The executable steps' roles, in execution order."""
        return tuple(step.role for step in self.steps)

    @property
    def is_atomic(self) -> bool:
        """Whether the whole chain may be rolled back on failure."""
        return self.failure_policy is FailurePolicy.ATOMIC


@dataclass(frozen=True)
class TableDDLResult:
    """What a plan actually did.

    ``executed`` holds the formatted ``(sql, params)`` pairs that ran, in order.
    Under ``dry_run`` it holds the pairs that *would* run and nothing was sent
    to the backend.  ``rolled_back`` is true when the chain failed inside a
    transaction that was rolled back, so the database is back at its start
    state.
    """

    plan: TableDDLPlan
    executed: Tuple[Tuple[str, Any], ...] = ()
    dry_run: bool = False
    rolled_back: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "executed", tuple(self.executed or ()))

    @property
    def count(self) -> int:
        """How many statements ran (or would run under dry-run)."""
        return len(self.executed)

    @property
    def operation(self) -> TableDDLOperation:
        return self.plan.operation

    @property
    def table_name(self) -> str:
        return self.plan.table_name

    @property
    def failure_policy(self) -> FailurePolicy:
        return self.plan.failure_policy

    @property
    def advisories(self) -> Tuple[TableAdvisory, ...]:
        return self.plan.advisories

    def statements_sql(self) -> Tuple[str, ...]:
        """The SQL that ran (or would run), without parameters."""
        return tuple(sql for sql, _ in self.executed)


class TableDDLExecutionError(RuntimeError):
    """A plan failed part-way through.

    ``executed`` are the statements that were applied and still are; a
    transaction-backed chain reports ``rolled_back=True`` and an empty
    ``executed`` because nothing survives the rollback.  ``attempted`` counts
    the statements that were tried, including the failing one.
    """

    def __init__(
        self,
        plan: TableDDLPlan,
        *,
        executed: Tuple[Tuple[str, Any], ...] = (),
        attempted: Optional[int] = None,
        rolled_back: bool = False,
        cause: Optional[BaseException] = None,
    ) -> None:
        self.plan = plan
        self.executed = tuple(executed or ())
        self.attempted = len(self.executed) if attempted is None else attempted
        self.rolled_back = rolled_back
        self.cause = cause

        role = ""
        if plan.steps and 0 < self.attempted <= len(plan.steps):
            role = f" (role {plan.steps[self.attempted - 1].role.value})"
        outcome = (
            "the backend rolled the chain back, so nothing remains applied"
            if rolled_back
            else (
                f"{len(self.executed)} statement(s) had already been applied " "and remain applied"
            )
        )
        super().__init__(
            f"{plan.operation.value} of table {plan.table_name!r} failed after "
            f"{self.attempted} of {len(plan.statements)} statement(s){role}: "
            f"{outcome}. Cause: {cause}"
        )


class TableDDLExecutor:
    """Apply a plan with the promise its backend made (synchronous)."""

    def __init__(self, backend: Any) -> None:
        self.backend = backend

    def execute(self, plan: TableDDLPlan, *, dry_run: bool = False) -> TableDDLResult:
        """Apply (or only format, under *dry_run*) every statement in *plan*."""
        formatted = self._format(plan)
        if dry_run:
            return TableDDLResult(plan=plan, executed=formatted, dry_run=True)
        try:
            if plan.failure_policy is FailurePolicy.ATOMIC:
                return self._execute_atomically(plan, formatted)
            return self._execute_reporting(plan, formatted)
        finally:
            self._invalidate_introspection()

    def _invalidate_introspection(self) -> None:
        """A schema-changing chain invalidates every cached introspected scope.

        It runs after a partial failure too: the steps that were applied did
        change the schema, and a cached "table missing" would lie about it.
        """
        try:
            introspector = self.backend.introspector
        except AttributeError:
            return
        invalidate = getattr(introspector, "invalidate_cache", None)
        if callable(invalidate):
            invalidate()

    @staticmethod
    def _format(plan: TableDDLPlan) -> Tuple[Tuple[str, Any], ...]:
        """Format every statement before any of them runs.

        Formatting the whole chain first means a formatting failure surfaces
        before the database is touched, so a plan that cannot be spelled is
        never half-applied.
        """
        return tuple(statement.to_sql() for statement in plan.statements)

    def _execute_atomically(
        self,
        plan: TableDDLPlan,
        formatted: Tuple[Tuple[str, Any], ...],
    ) -> TableDDLResult:
        applied = 0
        try:
            with self.backend.transaction():
                for sql, params in formatted:
                    self._run(sql, params)
                    applied += 1
        except Exception as exc:
            raise TableDDLExecutionError(
                plan, executed=(), attempted=applied + 1, rolled_back=True, cause=exc
            ) from exc
        return TableDDLResult(plan=plan, executed=formatted)

    def _execute_reporting(
        self,
        plan: TableDDLPlan,
        formatted: Tuple[Tuple[str, Any], ...],
    ) -> TableDDLResult:
        executed = []
        for position, (sql, params) in enumerate(formatted):
            try:
                self._run(sql, params)
            except Exception as exc:
                raise TableDDLExecutionError(
                    plan,
                    executed=tuple(executed),
                    attempted=position + 1,
                    cause=exc,
                ) from exc
            executed.append((sql, params))
        return TableDDLResult(plan=plan, executed=tuple(executed))

    def _run(self, sql: str, params: Any) -> None:
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        self.backend.execute(sql, params, options=ExecutionOptions(stmt_type=StatementType.DDL))


class AsyncTableDDLExecutor:
    """Apply a plan with the promise its backend made (asynchronous)."""

    def __init__(self, backend: Any) -> None:
        self.backend = backend

    async def execute(self, plan: TableDDLPlan, *, dry_run: bool = False) -> TableDDLResult:
        """Apply asynchronously (or only format, under *dry_run*) every statement in *plan*."""
        formatted = self._format(plan)
        if dry_run:
            return TableDDLResult(plan=plan, executed=formatted, dry_run=True)
        try:
            if plan.failure_policy is FailurePolicy.ATOMIC:
                return await self._execute_atomically(plan, formatted)
            return await self._execute_reporting(plan, formatted)
        finally:
            self._invalidate_introspection()

    def _invalidate_introspection(self) -> None:
        """A schema-changing chain invalidates every cached introspected scope."""
        try:
            introspector = self.backend.introspector
        except AttributeError:
            return
        invalidate = getattr(introspector, "invalidate_cache", None)
        if callable(invalidate):
            invalidate()

    @staticmethod
    def _format(plan: TableDDLPlan) -> Tuple[Tuple[str, Any], ...]:
        return tuple(statement.to_sql() for statement in plan.statements)

    async def _execute_atomically(
        self,
        plan: TableDDLPlan,
        formatted: Tuple[Tuple[str, Any], ...],
    ) -> TableDDLResult:
        applied = 0
        try:
            async with self.backend.transaction():
                for sql, params in formatted:
                    await self._run(sql, params)
                    applied += 1
        except Exception as exc:
            raise TableDDLExecutionError(
                plan, executed=(), attempted=applied + 1, rolled_back=True, cause=exc
            ) from exc
        return TableDDLResult(plan=plan, executed=formatted)

    async def _execute_reporting(
        self,
        plan: TableDDLPlan,
        formatted: Tuple[Tuple[str, Any], ...],
    ) -> TableDDLResult:
        executed = []
        for position, (sql, params) in enumerate(formatted):
            try:
                await self._run(sql, params)
            except Exception as exc:
                raise TableDDLExecutionError(
                    plan,
                    executed=tuple(executed),
                    attempted=position + 1,
                    cause=exc,
                ) from exc
            executed.append((sql, params))
        return TableDDLResult(plan=plan, executed=tuple(executed))

    async def _run(self, sql: str, params: Any) -> None:
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        await self.backend.execute(
            sql, params, options=ExecutionOptions(stmt_type=StatementType.DDL)
        )
