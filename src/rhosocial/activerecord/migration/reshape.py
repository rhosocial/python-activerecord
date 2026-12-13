# src/rhosocial/activerecord/migration/reshape.py
"""Table reshape orchestration: one plan, ordered phases, honest failure.

A reshape is planned by the backend (``TableReshapeSuggestion``) and executed
here in the order every engine needs: create the staging table, copy or move
the rows, validate, swap names, repair after the swap, clean up.  The executor
adds only what the suggestions cannot know -- batching with a checkpoint, the
phase boundaries, and what a failure leaves behind.

The promise is never stronger than the backend's: a swap reported as a
sequential window may leave the old name briefly absent, and a failure after
the swap is reported with the tables it left in place rather than rolled back
silently.  A copy that fails keeps its checkpoint so a retry resumes; a swap
that fails is undone with the backend's rollback statements when it supplied
them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, List, Optional, Protocol, Tuple, runtime_checkable

from ..backend.suggestion import (
    DataCopyRoute,
    DataCopySuggestion,
    ReshapeMode,
    ReshapeRoute,
    ReshapeStep,
    ReshapeStepRole,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapSuggestion,
)
from .record import MigrationPhaseRecord, MigrationPhaseStore, encode_checkpoint

__all__ = [
    "ReshapePhase",
    "ReshapePhaseStatus",
    "ReshapePhaseResult",
    "ReshapeResult",
    "ReshapeExecutionError",
    "ReshapeCheckpointStore",
    "InMemoryReshapeCheckpointStore",
    "ReshapePlan",
    "ReshapeExecutor",
    "AsyncReshapeExecutor",
]


class ReshapePhase(str, Enum):
    """The ordered phases of one reshape execution."""

    __str__ = str.__str__

    PREFLIGHT = "preflight"
    NATIVE_REBUILD = "native_rebuild"
    CREATE_STAGING = "create_staging"
    COPY = "copy"
    VALIDATE = "validate"
    SWAP = "swap"
    POST_SWAP = "post_swap"
    CLEANUP = "cleanup"


#: Execution order. A failure stops the run; later phases are not attempted.
RESHAPE_PHASE_ORDER: Tuple[ReshapePhase, ...] = (
    ReshapePhase.PREFLIGHT,
    ReshapePhase.NATIVE_REBUILD,
    ReshapePhase.CREATE_STAGING,
    ReshapePhase.COPY,
    ReshapePhase.VALIDATE,
    ReshapePhase.SWAP,
    ReshapePhase.POST_SWAP,
    ReshapePhase.CLEANUP,
)


class ReshapePhaseStatus(str, Enum):
    """What happened to one phase."""

    __str__ = str.__str__

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class ReshapePhaseResult:
    """One phase's outcome: the rendered statements and where it stopped.

    ``executed`` holds the ``(sql, params)`` pairs that ran (or would run under
    dry-run), in order.  ``checkpoint`` is the last copied key after a copy
    phase, so a retry can resume from it.  A failed phase carries ``error``;
    the phases after it have no result at all because they never started.
    """

    phase: ReshapePhase
    status: ReshapePhaseStatus
    executed: Tuple[Tuple[str, Any], ...] = ()
    checkpoint: Optional[Tuple[Any, ...]] = None
    error: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "phase", ReshapePhase(self.phase))
        object.__setattr__(self, "status", ReshapePhaseStatus(self.status))
        object.__setattr__(self, "executed", tuple(self.executed or ()))
        if self.checkpoint is not None:
            object.__setattr__(self, "checkpoint", tuple(self.checkpoint))

    @property
    def succeeded(self) -> bool:
        """Whether the phase finished or was skipped without an error."""
        return self.status in (
            ReshapePhaseStatus.COMPLETED,
            ReshapePhaseStatus.SKIPPED,
        )

    def sql(self) -> Tuple[str, ...]:
        """The rendered SQL of this phase, without parameters."""
        return tuple(sql for sql, _ in self.executed)


@dataclass(frozen=True)
class ReshapeResult:
    """Everything a reshape run did, phase by phase.

    ``phases`` is a prefix of :data:`RESHAPE_PHASE_ORDER`: it stops at the first
    failure.  ``applied_swaps`` counts the swaps that completed, which is what
    tells a caller whether the live tables were already renamed when a later
    phase failed.
    """

    plan: "ReshapePlan"
    phases: Tuple[ReshapePhaseResult, ...] = ()
    dry_run: bool = False
    applied_swaps: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "phases", tuple(self.phases or ()))

    @property
    def completed(self) -> bool:
        """Whether every phase ran and none failed (rendered under dry-run)."""
        return (
            tuple(phase.phase for phase in self.phases) == RESHAPE_PHASE_ORDER
            and all(phase.succeeded for phase in self.phases)
        )

    @property
    def failed(self) -> Optional[ReshapePhaseResult]:
        """The failed phase, if the run stopped early."""
        for phase in self.phases:
            if phase.status is ReshapePhaseStatus.FAILED:
                return phase
        return None

    @property
    def partial(self) -> bool:
        """Whether some names were swapped before the run failed."""
        return self.failed is not None and self.applied_swaps > 0

    def statements_sql(self) -> Tuple[str, ...]:
        """Every rendered statement of the run, in execution order."""
        return tuple(sql for phase in self.phases for sql in phase.sql())

    def rendered(self) -> Tuple[Tuple[str, Any], ...]:
        """Every rendered ``(sql, params)`` pair of the run, in order."""
        return tuple(pair for phase in self.phases for pair in phase.executed)

    def report(self) -> str:
        """A one-line-per-phase text summary."""
        lines = [f"reshape of {self.plan.describe()} ({'dry run' if self.dry_run else 'run'})"]
        for phase in self.phases:
            detail = ""
            if phase.checkpoint is not None:
                detail = f" checkpoint={phase.checkpoint!r}"
            if phase.error:
                detail += f" error={phase.error}"
            lines.append(
                f"  {phase.phase.value}: {phase.status.value} "
                f"({len(phase.executed)} statement(s)){detail}"
            )
        return "\n".join(lines)


class ReshapeExecutionError(RuntimeError):
    """A reshape phase failed; ``result`` says what remains applied."""

    def __init__(self, result: ReshapeResult) -> None:
        self.result = result
        failed = result.failed
        phase = failed.phase.value if failed is not None else "preflight"
        detail = failed.error if failed is not None else ""
        if result.partial:
            state = (
                f"{result.applied_swaps} swap(s) had already renamed the live tables; "
                f"they were not silently undone"
            )
        else:
            state = "no live table name was swapped"
        super().__init__(
            f"reshape of {result.plan.describe()} failed in {phase}: {detail}. {state}."
        )


@runtime_checkable
class ReshapeCheckpointStore(Protocol):
    """Where a copy remembers its last committed chunk key.

    The executor saves after every batch, so an interrupted copy resumes from
    the last complete batch instead of from zero.  A store is keyed by
    ``<source>-><staging>``; clearing it is the caller's decision once the
    reshape is complete.
    """

    def load(self, key: str) -> Optional[Tuple[Any, ...]]: ...

    def save(self, key: str, checkpoint: Tuple[Any, ...]) -> None: ...

    def clear(self, key: str) -> None: ...


class InMemoryReshapeCheckpointStore:
    """Process-local checkpoint store; the default for one executor run."""

    def __init__(self) -> None:
        self._checkpoints: dict = {}

    def load(self, key: str) -> Optional[Tuple[Any, ...]]:
        return self._checkpoints.get(key)

    def save(self, key: str, checkpoint: Tuple[Any, ...]) -> None:
        self._checkpoints[key] = tuple(checkpoint)

    def clear(self, key: str) -> None:
        self._checkpoints.pop(key, None)


@dataclass(frozen=True)
class ReshapePlan:
    """A backend's reshape answer paired with the request it answered.

    The request supplies the final names, the staging and backup names and the
    column mappings; the answer supplies the route, the ordered steps and the
    swap/copy sub-answers.  A plan is actionable only when the answer is valued
    and every sub-answer it relies on is actionable too.
    """

    dialect: Any
    request: TableReshapeRequest
    answer: TableReshapeSuggestion

    def __post_init__(self) -> None:
        if self.dialect is None:
            raise ValueError("a reshape plan needs the dialect its tables render with")
        if not isinstance(self.request, TableReshapeRequest):
            raise TypeError("request must be a TableReshapeRequest")
        if not isinstance(self.answer, TableReshapeSuggestion):
            raise TypeError("answer must be a TableReshapeSuggestion")

    @property
    def mode(self) -> ReshapeMode:
        return self.request.mode

    @property
    def route(self) -> Any:
        return self.answer.route

    @property
    def swaps(self) -> Tuple[TableSwapSuggestion, ...]:
        return tuple(self.answer.swaps)

    @property
    def copies(self) -> Tuple[DataCopySuggestion, ...]:
        return tuple(self.answer.copies)

    @property
    def is_actionable(self) -> bool:
        """Whether every part this executor would run is executable."""
        if not self.answer.is_actionable:
            return False
        if any(step.statement is None for step in self.answer.steps):
            return False
        if self.route is ReshapeRoute.NATIVE:
            return self.answer.native is not None and self.answer.native.is_actionable
        return (
            bool(self.answer.swaps)
            and all(swap.is_actionable for swap in self.answer.swaps)
            and bool(self.answer.copies)
            and all(copy.is_actionable for copy in self.answer.copies)
        )

    @property
    def is_native(self) -> bool:
        """Whether the answer is a single backend-native rebuild.

        The route is the authority: a backend that reports ``NATIVE`` is run
        natively even if it also published shadow sub-answers.
        """
        return self.route is ReshapeRoute.NATIVE

    def steps(self, role: ReshapeStepRole) -> Tuple[ReshapeStep, ...]:
        """The answer's steps carrying *role*, in answer order."""
        return tuple(step for step in self.answer.steps if step.role is role)

    def staging_table(self, index: int) -> Any:
        """The staging table reference for target *index*."""
        from ..backend.expression.objects import Table

        target = self.request.targets[index]
        return Table(
            self.dialect,
            self.request.staging_names[index],
            schema_name=getattr(target, "schema_name", None),
        )

    def backup_table(self, index: int) -> Any:
        """The backup table reference for source *index*."""
        from ..backend.expression.objects import Table

        source = self.request.sources[index]
        return Table(
            self.dialect,
            self.request.backup_names[index],
            schema_name=getattr(source, "schema_name", None),
        )

    def describe(self) -> str:
        """A short human-readable identity of what is being reshaped."""
        sources = ", ".join(str(table.name) for table in self.request.sources)
        targets = ", ".join(str(table.name) for table in self.request.targets)
        return f"{sources} -> {targets} ({self.mode.value}, {self.route.value})"


class ReshapeExecutor:
    """Run one reshape plan phase by phase, with a resumable copy.

    ``batch_size`` is the fallback row budget when the copy answer names none;
    ``verify_counts`` compares source and staging row counts before the swap for
    a one-to-one reshape (split and merge answers carry their own validation
    because a target's rows need not equal a source's).  ``drop_backups`` is
    off by default: a backup is the only way back after the swap.
    """

    def __init__(
        self,
        backend: Any,
        *,
        checkpoint_store: Optional[ReshapeCheckpointStore] = None,
        batch_size: Optional[int] = None,
        verify_counts: bool = True,
        drop_backups: bool = False,
        phase_store: Optional[MigrationPhaseStore] = None,
        version: str = "",
    ) -> None:
        self.backend = backend
        self.checkpoint_store = (
            checkpoint_store if checkpoint_store is not None else InMemoryReshapeCheckpointStore()
        )
        self.batch_size = batch_size
        self.verify_counts = verify_counts
        self.drop_backups = drop_backups
        self.phase_store = phase_store
        self.version = version

    @property
    def dialect(self) -> Any:
        return self.backend.dialect

    def plan(self, request: TableReshapeRequest) -> ReshapePlan:
        """Ask the backend how to reshape, and pair the answer with the request."""
        from ..backend.suggestion.protocols import TableReshapeSuggestionSupport

        if not isinstance(self.dialect, TableReshapeSuggestionSupport):
            raise NotImplementedError(
                f"{type(self.dialect).__name__} has no table-reshape suggestion "
                f"protocol; reshaping is not available on this backend"
            )
        return ReshapePlan(
            dialect=self.dialect,
            request=request,
            answer=self.dialect.suggest_table_reshape(request),
        )

    def reshape(self, request: TableReshapeRequest, *, dry_run: bool = False) -> ReshapeResult:
        """Plan and execute in one call."""
        return self.execute(self.plan(request), dry_run=dry_run)

    def execute(self, plan: ReshapePlan, *, dry_run: bool = False) -> ReshapeResult:
        """Run *plan*; raise :class:`ReshapeExecutionError` on the first failure."""
        result = self._run(plan, dry_run=dry_run)
        self._record(plan, result)
        if result.failed is not None:
            raise ReshapeExecutionError(result)
        return result

    def _record(self, plan: ReshapePlan, result: ReshapeResult) -> None:
        """Persist every phase outcome once the run has stopped.

        A dry run writes nothing.  A failed run records the phases that ran,
        including the failed one, so the stored row is the truth and not an
        optimistic "completed".
        """
        if self.phase_store is None or result.dry_run:
            return
        target = plan.request.targets[0].name if plan.request.targets else None
        staging = plan.request.staging_names[0] if plan.request.staging_names else None
        backup = plan.request.backup_names[0] if plan.request.backup_names else None
        for phase in result.phases:
            self.phase_store.record_phase(
                MigrationPhaseRecord(
                    version=self.version,
                    phase=phase.phase.value,
                    status=phase.status.value,
                    target=target,
                    checkpoint=encode_checkpoint(phase.checkpoint),
                    staging=staging,
                    backup=backup,
                    error_message=phase.error or None,
                    recorded_at=datetime.now(),
                )
            )

    # -- phases --------------------------------------------------------------

    def _run(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapeResult:
        phases: List[ReshapePhaseResult] = []
        applied_swaps = 0

        problem = self._preflight_problem(plan)
        if problem:
            phases.append(
                ReshapePhaseResult(
                    ReshapePhase.PREFLIGHT, ReshapePhaseStatus.FAILED, error=problem
                )
            )
            return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
        phases.append(ReshapePhaseResult(ReshapePhase.PREFLIGHT, ReshapePhaseStatus.COMPLETED))

        if plan.is_native:
            native = plan.answer.native
            phase = self._run_statements(
                ReshapePhase.NATIVE_REBUILD, tuple(native.statements), dry_run=dry_run
            )
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
            for skipped in (
                ReshapePhase.CREATE_STAGING,
                ReshapePhase.COPY,
                ReshapePhase.VALIDATE,
                ReshapePhase.SWAP,
            ):
                phases.append(ReshapePhaseResult(skipped, ReshapePhaseStatus.SKIPPED))
            post = self._run_post_swap(plan, dry_run=dry_run)
            phases.append(post)
            if post.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
            phases.append(self._run_cleanup(plan, dry_run=dry_run))
            return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

        phases.append(
            ReshapePhaseResult(ReshapePhase.NATIVE_REBUILD, ReshapePhaseStatus.SKIPPED)
        )
        try:
            phase = self._run_create_staging(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase = self._run_copy(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase = self._run_validate(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase, applied_swaps = self._run_swap(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(
                    plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
                )

            phase = self._run_post_swap(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(
                    plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
                )

            phases.append(self._run_cleanup(plan, dry_run=dry_run))
        finally:
            self._invalidate_introspection()
        return ReshapeResult(
            plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
        )

    def _preflight_problem(self, plan: ReshapePlan) -> str:
        """Why *plan* cannot run, or an empty string when it can."""
        answer = plan.answer
        if not answer.is_actionable:
            return answer.reason or (
                f"the backend answered {answer.status.value}/{answer.state.value}"
            )
        if not plan.is_actionable:
            return "a step or sub-answer the executor needs has no executable payload"
        if not plan.is_native:
            expected = (
                len(plan.request.targets)
                if plan.mode is not ReshapeMode.MERGE
                else len(plan.request.sources)
            )
            if len(plan.copies) != expected:
                return (
                    f"the answer carries {len(plan.copies)} copy route(s) for "
                    f"{expected} source/target pair(s)"
                )
            if len(plan.swaps) != len(plan.request.targets):
                return (
                    f"the answer carries {len(plan.swaps)} swap(s) for "
                    f"{len(plan.request.targets)} target(s)"
                )
            for position, copy in enumerate(plan.copies):
                if copy.route is DataCopyRoute.INSERT_SELECT:
                    mapping_index = 0 if plan.mode is ReshapeMode.MERGE else position
                    mappings = plan.request.column_mappings
                    if not mappings or mapping_index >= len(mappings) or not mappings[mapping_index]:
                        return (
                            "an INSERT ... SELECT copy needs an explicit column mapping "
                            f"for pair {position}; supply column_mappings in the request"
                        )
        return ""

    def _run_create_staging(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        statements = tuple(
            step.statement for step in plan.steps(ReshapeStepRole.CREATE_STAGING)
        )
        return self._run_statements(ReshapePhase.CREATE_STAGING, statements, dry_run=dry_run)

    def _copy_pairs(self, plan: ReshapePlan) -> Tuple[Tuple[Any, Any, Tuple[Tuple[str, str], ...]], ...]:
        """``(source, staging, mapping)`` for every copy route of the answer."""
        pairs = []
        for position in range(len(plan.copies)):
            if plan.mode is ReshapeMode.MERGE:
                source = plan.request.sources[position]
                target_index = 0
            else:
                source = plan.request.sources[0]
                target_index = position
            staging = plan.staging_table(target_index)
            mapping = (
                plan.request.column_mappings[target_index]
                if plan.request.column_mappings
                else ()
            )
            pairs.append((source, staging, mapping))
        return tuple(pairs)

    def _run_copy(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        executed: List[Tuple[str, Any]] = []
        checkpoint: Optional[Tuple[Any, ...]] = None
        for copy, (source, staging, mapping) in zip(plan.copies, self._copy_pairs(plan)):
            key = f"{source.name}->{staging.name}"
            last = self.checkpoint_store.load(key)
            if copy.route is DataCopyRoute.INSERT_SELECT:
                try:
                    last = self._copy_in_batches(
                        copy, source, staging, mapping, key, last, executed, dry_run
                    )
                except Exception as exc:
                    return ReshapePhaseResult(
                        ReshapePhase.COPY,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        checkpoint=last,
                        error=str(exc),
                    )
                checkpoint = last
            else:
                try:
                    for statement in copy.copy_statements:
                        rendered = statement.to_sql()
                        if not dry_run:
                            self._execute_ddl(*rendered)
                        executed.append(rendered)
                except Exception as exc:
                    return ReshapePhaseResult(
                        ReshapePhase.COPY,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        checkpoint=checkpoint,
                        error=str(exc),
                    )
        return ReshapePhaseResult(
            ReshapePhase.COPY,
            ReshapePhaseStatus.COMPLETED,
            executed=tuple(executed),
            checkpoint=checkpoint,
        )

    def _copy_in_batches(
        self,
        copy: DataCopySuggestion,
        source: Any,
        staging: Any,
        mapping: Tuple[Tuple[str, str], ...],
        key: str,
        last: Optional[Tuple[Any, ...]],
        executed: List[Tuple[str, Any]],
        dry_run: bool,
    ) -> Optional[Tuple[Any, ...]]:
        limit = copy.batch_limit or self.batch_size or 1000
        keys = tuple(copy.chunk_key)
        order = tuple(copy.order_key) or keys
        if dry_run:
            rendered = self._copy_statement(
                source, staging, mapping, keys, last, None, order, limit,
                source_filter=copy.source_filter,
            ).to_sql()
            executed.append(rendered)
            return last
        while True:
            probe = self._probe_statement(
                source, keys, last, order, limit, source_filter=copy.source_filter
            )
            sql, params = probe.to_sql()
            rows = self.backend.execute(
                sql, params, options=self._options(statement_type="DQL")
            ).data or []
            if not rows:
                break
            row = rows[-1]
            upper = (
                tuple(row.values())
                if isinstance(row, dict)
                else tuple(row)
            )
            statement = self._copy_statement(
                source, staging, mapping, keys, last, upper, order, limit,
                source_filter=copy.source_filter,
            )
            rendered = statement.to_sql()
            self._execute_dml(*rendered)
            executed.append(rendered)
            if self.checkpoint_store is not None:
                self.checkpoint_store.save(key, upper)
            last = upper
        return last

    # -- statement builders --------------------------------------------------

    def _probe_statement(
        self,
        source: Any,
        keys: Tuple[str, ...],
        last: Optional[Tuple[Any, ...]],
        order: Tuple[str, ...],
        limit: int,
        source_filter: Optional[Any] = None,
    ) -> Any:
        from ..backend.expression import (
            Column,
            LimitOffsetClause,
            NamedRelationRef,
            OrderByClause,
            QueryStatement,
            WhereClause,
        )

        condition = self._key_after(keys, last) if last is not None else None
        if source_filter is not None:
            condition = (
                source_filter if condition is None else source_filter & condition
            )
        return QueryStatement(
            self.dialect,
            select=[Column(self.dialect, name) for name in keys],
            from_=NamedRelationRef(self.dialect, source),
            where=(
                WhereClause(self.dialect, condition=condition)
                if condition is not None
                else None
            ),
            order_by=OrderByClause(
                self.dialect, expressions=[(Column(self.dialect, name), "ASC") for name in order]
            ),
            limit_offset=LimitOffsetClause(self.dialect, limit=limit),
        )

    def _copy_statement(
        self,
        source: Any,
        staging: Any,
        mapping: Tuple[Tuple[str, str], ...],
        keys: Tuple[str, ...],
        lower: Optional[Tuple[Any, ...]],
        upper: Optional[Tuple[Any, ...]],
        order: Tuple[str, ...],
        limit: int,
        source_filter: Optional[Any] = None,
    ) -> Any:
        from ..backend.expression import (
            Column,
            InsertStatement,
            LimitOffsetClause,
            NamedRelationRef,
            OrderByClause,
            QueryStatement,
            SelectSource,
            WhereClause,
        )

        condition = None
        if lower is not None:
            condition = self._key_after(keys, lower)
        if upper is not None:
            through = self._key_through(keys, upper)
            condition = through if condition is None else condition & through
        if source_filter is not None:
            condition = (
                source_filter if condition is None else source_filter & condition
            )
        select = QueryStatement(
            self.dialect,
            select=[Column(self.dialect, source_name) for source_name, _ in mapping],
            from_=NamedRelationRef(self.dialect, source),
            where=WhereClause(self.dialect, condition=condition) if condition is not None else None,
            order_by=OrderByClause(
                self.dialect, expressions=[(Column(self.dialect, name), "ASC") for name in order]
            ),
            limit_offset=LimitOffsetClause(self.dialect, limit=limit),
        )
        return InsertStatement(
            self.dialect,
            into=staging,
            source=SelectSource(self.dialect, select),
            columns=[target_name for _, target_name in mapping],
        )

    def _key_after(self, keys: Tuple[str, ...], values: Tuple[Any, ...]) -> Any:
        """The lexicographic predicate ``key > values`` for a tuple key."""
        from ..backend.expression import Column, LogicalPredicate, Parameter
        from ..backend.expression.predicates import ComparisonPredicate

        terms = []
        for position, name in enumerate(keys):
            parts = [
                ComparisonPredicate(
                    self.dialect,
                    "eq",
                    Column(self.dialect, keys[index]),
                    Parameter(self.dialect, values[index]),
                )
                for index in range(position)
            ]
            parts.append(
                ComparisonPredicate(
                    self.dialect,
                    "gt",
                    Column(self.dialect, name),
                    Parameter(self.dialect, values[position]),
                )
            )
            terms.append(
                parts[0]
                if len(parts) == 1
                else LogicalPredicate(self.dialect, "AND", *parts)
            )
        return (
            terms[0]
            if len(terms) == 1
            else LogicalPredicate(self.dialect, "OR", *terms)
        )

    def _key_through(self, keys: Tuple[str, ...], values: Tuple[Any, ...]) -> Any:
        """The lexicographic predicate ``key <= values`` for a tuple key."""
        from ..backend.expression import Column, LogicalPredicate, Parameter
        from ..backend.expression.predicates import ComparisonPredicate

        terms = []
        for position, name in enumerate(keys):
            parts = [
                ComparisonPredicate(
                    self.dialect,
                    "eq",
                    Column(self.dialect, keys[index]),
                    Parameter(self.dialect, values[index]),
                )
                for index in range(position)
            ]
            parts.append(
                ComparisonPredicate(
                    self.dialect,
                    "lt",
                    Column(self.dialect, name),
                    Parameter(self.dialect, values[position]),
                )
            )
            terms.append(
                parts[0]
                if len(parts) == 1
                else LogicalPredicate(self.dialect, "AND", *parts)
            )
        equal = [
            ComparisonPredicate(
                self.dialect,
                "eq",
                Column(self.dialect, name),
                Parameter(self.dialect, values[position]),
            )
            for position, name in enumerate(keys)
        ]
        terms.append(
            equal[0]
            if len(equal) == 1
            else LogicalPredicate(self.dialect, "AND", *equal)
        )
        return (
            terms[0]
            if len(terms) == 1
            else LogicalPredicate(self.dialect, "OR", *terms)
        )

    def _count_statement(self, table: Any) -> Any:
        from ..backend.expression import FunctionCall, NamedRelationRef, QueryStatement
        from ..backend.expression.value_types import AllColumnsWildcard

        return QueryStatement(
            self.dialect,
            select=[FunctionCall(self.dialect, "COUNT", AllColumnsWildcard(self.dialect))],
            from_=NamedRelationRef(self.dialect, table),
        )

    # -- remaining phases ----------------------------------------------------

    def _run_validate(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        statements: List[Any] = []
        for copy in plan.copies:
            statements.extend(copy.validation)
        counts_checked = False
        if self.verify_counts and plan.mode is ReshapeMode.RESHAPE and not plan.is_native:
            statements.append(self._count_statement(plan.request.sources[0]))
            statements.append(self._count_statement(plan.staging_table(0)))
            counts_checked = True
        if not statements:
            return ReshapePhaseResult(ReshapePhase.VALIDATE, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        try:
            counts: List[int] = []
            for statement in statements:
                rendered = statement.to_sql()
                if dry_run:
                    executed.append(rendered)
                    continue
                data = self.backend.execute(
                    *rendered, options=self._options(statement_type="DQL")
                ).data
                executed.append(rendered)
                if counts_checked:
                    rows = data or ()
                    if not rows:
                        counts.append(0)
                    else:
                        row = rows[0]
                        if isinstance(row, dict):
                            counts.append(int(next(iter(row.values()))))
                        else:
                            counts.append(int(row[0]))
            if counts_checked and not dry_run and counts and counts[0] != counts[-1]:
                return ReshapePhaseResult(
                    ReshapePhase.VALIDATE,
                    ReshapePhaseStatus.FAILED,
                    executed=tuple(executed),
                    error=(
                        f"row count mismatch before swap: source={counts[0]} "
                        f"staging={counts[-1]}"
                    ),
                )
        except Exception as exc:
            return ReshapePhaseResult(
                ReshapePhase.VALIDATE,
                ReshapePhaseStatus.FAILED,
                executed=tuple(executed),
                error=str(exc),
            )
        return ReshapePhaseResult(
            ReshapePhase.VALIDATE, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    def _run_swap(self, plan: ReshapePlan, *, dry_run: bool):
        executed: List[Tuple[str, Any]] = []
        applied = 0
        for swap in plan.swaps:
            try:
                for statement in swap.statements:
                    rendered = statement.to_sql()
                    if not dry_run:
                        self._execute_ddl(*rendered)
                    executed.append(rendered)
            except Exception as exc:
                undone = self._undo_swaps(plan, applied, executed, dry_run=dry_run)
                detail = f"{exc}"
                if undone:
                    detail += f"; attempted {undone} rollback statement(s)"
                else:
                    detail += "; no rollback statement was available"
                return (
                    ReshapePhaseResult(
                        ReshapePhase.SWAP,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        error=detail,
                    ),
                    applied,
                )
            applied += 1
        return (
            ReshapePhaseResult(
                ReshapePhase.SWAP, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
            ),
            applied,
        )

    def _undo_swaps(
        self,
        plan: ReshapePlan,
        applied: int,
        executed: List[Tuple[str, Any]],
        *,
        dry_run: bool,
    ) -> int:
        """Run the completed swaps' rollback statements, newest first."""
        undone = 0
        for swap in reversed(plan.swaps[:applied]):
            for statement in swap.rollback_statements:
                try:
                    rendered = statement.to_sql()
                    if not dry_run:
                        self._execute_ddl(*rendered)
                    executed.append(rendered)
                    undone += 1
                except Exception:
                    return undone
        return undone

    def _run_post_swap(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        statements: List[Any] = [
            step.statement for step in plan.steps(ReshapeStepRole.POST_SWAP)
        ]
        for copy in plan.copies:
            statements.extend(copy.post_copy_statements)
        if not statements:
            return ReshapePhaseResult(ReshapePhase.POST_SWAP, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        try:
            for statement in statements:
                rendered = statement.to_sql()
                if not dry_run:
                    self._execute_ddl(*rendered)
                executed.append(rendered)
        except Exception as exc:
            undone = self._undo_swaps(
                plan, len(plan.swaps), executed, dry_run=dry_run
            )
            detail = f"{exc}"
            if undone:
                detail += f"; swapped names were restored with {undone} rollback statement(s)"
            else:
                detail += "; the swap could not be reversed and the names stay swapped"
            return ReshapePhaseResult(
                ReshapePhase.POST_SWAP,
                ReshapePhaseStatus.FAILED,
                executed=tuple(executed),
                error=detail,
            )
        return ReshapePhaseResult(
            ReshapePhase.POST_SWAP, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    def _run_cleanup(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        statements: List[Any] = [
            step.statement for step in plan.steps(ReshapeStepRole.CLEANUP)
        ]
        if self.drop_backups and not plan.is_native:
            from ..backend.expression.statements import DropTableStatement

            for position in range(len(plan.request.backup_names)):
                statements.append(
                    DropTableStatement(
                        self.dialect,
                        plan.backup_table(position),
                        if_exists=self.dialect.supports_if_exists_table(),
                    )
                )
        if not statements:
            return ReshapePhaseResult(ReshapePhase.CLEANUP, ReshapePhaseStatus.SKIPPED)
        return self._run_statements(ReshapePhase.CLEANUP, tuple(statements), dry_run=dry_run)

    # -- primitives ----------------------------------------------------------

    def _run_statements(
        self, phase: ReshapePhase, statements: Tuple[Any, ...], *, dry_run: bool
    ) -> ReshapePhaseResult:
        if not statements:
            return ReshapePhaseResult(phase, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        for statement in statements:
            try:
                rendered = statement.to_sql()
                if not dry_run:
                    self._execute_ddl(*rendered)
                executed.append(rendered)
            except Exception as exc:
                return ReshapePhaseResult(
                    phase,
                    ReshapePhaseStatus.FAILED,
                    executed=tuple(executed),
                    error=str(exc),
                )
        return ReshapePhaseResult(
            phase, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    def _options(self, *, statement_type: str) -> Any:
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        return ExecutionOptions(stmt_type=getattr(StatementType, statement_type))

    def _execute_ddl(self, sql: str, params: Any) -> Any:
        return self.backend.execute(sql, params, options=self._options(statement_type="DDL"))

    def _execute_dml(self, sql: str, params: Any) -> Any:
        return self.backend.execute(sql, params, options=self._options(statement_type="DML"))

    def _invalidate_introspection(self) -> None:
        try:
            introspector = self.backend.introspector
        except AttributeError:
            return
        invalidate = getattr(introspector, "invalidate_cache", None)
        if callable(invalidate):
            invalidate()


class AsyncReshapeExecutor(ReshapeExecutor):
    """Asynchronous parity of :class:`ReshapeExecutor`.

    Every step that touches the database is awaited; the pure planning pieces
    (preflight, pair resolution, batch statement builders) are inherited
    unchanged, so the sync and async routes cannot drift apart in what they
    decide -- only in how they run it.
    """

    async def reshape(  # type: ignore[override]
        self, request: TableReshapeRequest, *, dry_run: bool = False
    ) -> ReshapeResult:
        """Plan and execute asynchronously in one call."""
        return await self.execute(self.plan(request), dry_run=dry_run)

    async def execute(  # type: ignore[override]
        self, plan: ReshapePlan, *, dry_run: bool = False
    ) -> ReshapeResult:
        """Run *plan* asynchronously; raise on the first failure."""
        result = await self._run_async(plan, dry_run=dry_run)
        self._record(plan, result)
        if result.failed is not None:
            raise ReshapeExecutionError(result)
        return result

    async def _run_async(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapeResult:
        phases: List[ReshapePhaseResult] = []
        applied_swaps = 0

        problem = self._preflight_problem(plan)
        if problem:
            phases.append(
                ReshapePhaseResult(
                    ReshapePhase.PREFLIGHT, ReshapePhaseStatus.FAILED, error=problem
                )
            )
            return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
        phases.append(ReshapePhaseResult(ReshapePhase.PREFLIGHT, ReshapePhaseStatus.COMPLETED))

        if plan.is_native:
            native = plan.answer.native
            phase = await self._run_statements_async(
                ReshapePhase.NATIVE_REBUILD, tuple(native.statements), dry_run=dry_run
            )
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
            for skipped in (
                ReshapePhase.CREATE_STAGING,
                ReshapePhase.COPY,
                ReshapePhase.VALIDATE,
                ReshapePhase.SWAP,
            ):
                phases.append(ReshapePhaseResult(skipped, ReshapePhaseStatus.SKIPPED))
            post = await self._post_swap_async(plan, dry_run=dry_run)
            phases.append(post)
            if post.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)
            phases.append(await self._cleanup_async(plan, dry_run=dry_run))
            return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

        phases.append(
            ReshapePhaseResult(ReshapePhase.NATIVE_REBUILD, ReshapePhaseStatus.SKIPPED)
        )
        try:
            phase = await self._create_staging_async(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase = await self._copy_async(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase = await self._validate_async(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(plan, tuple(phases), dry_run=dry_run)

            phase, applied_swaps = await self._swap_async(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(
                    plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
                )

            phase = await self._post_swap_async(plan, dry_run=dry_run)
            phases.append(phase)
            if phase.status is ReshapePhaseStatus.FAILED:
                return ReshapeResult(
                    plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
                )

            phases.append(await self._cleanup_async(plan, dry_run=dry_run))
        finally:
            self._invalidate_introspection()
        return ReshapeResult(
            plan, tuple(phases), dry_run=dry_run, applied_swaps=applied_swaps
        )

    async def _create_staging_async(
        self, plan: ReshapePlan, *, dry_run: bool
    ) -> ReshapePhaseResult:
        statements = tuple(
            step.statement for step in plan.steps(ReshapeStepRole.CREATE_STAGING)
        )
        return await self._run_statements_async(
            ReshapePhase.CREATE_STAGING, statements, dry_run=dry_run
        )

    async def _copy_async(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        executed: List[Tuple[str, Any]] = []
        checkpoint: Optional[Tuple[Any, ...]] = None
        for copy, (source, staging, mapping) in zip(plan.copies, self._copy_pairs(plan)):
            key = f"{source.name}->{staging.name}"
            last = self.checkpoint_store.load(key)
            if copy.route is DataCopyRoute.INSERT_SELECT:
                try:
                    last = await self._copy_in_batches_async(
                        copy, source, staging, mapping, key, last, executed, dry_run
                    )
                except Exception as exc:
                    return ReshapePhaseResult(
                        ReshapePhase.COPY,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        checkpoint=last,
                        error=str(exc),
                    )
                checkpoint = last
            else:
                try:
                    for statement in copy.copy_statements:
                        rendered = statement.to_sql()
                        if not dry_run:
                            await self._execute_ddl_async(*rendered)
                        executed.append(rendered)
                except Exception as exc:
                    return ReshapePhaseResult(
                        ReshapePhase.COPY,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        checkpoint=checkpoint,
                        error=str(exc),
                    )
        return ReshapePhaseResult(
            ReshapePhase.COPY,
            ReshapePhaseStatus.COMPLETED,
            executed=tuple(executed),
            checkpoint=checkpoint,
        )

    async def _copy_in_batches_async(
        self,
        copy: DataCopySuggestion,
        source: Any,
        staging: Any,
        mapping: Tuple[Tuple[str, str], ...],
        key: str,
        last: Optional[Tuple[Any, ...]],
        executed: List[Tuple[str, Any]],
        dry_run: bool,
    ) -> Optional[Tuple[Any, ...]]:
        limit = copy.batch_limit or self.batch_size or 1000
        keys = tuple(copy.chunk_key)
        order = tuple(copy.order_key) or keys
        if dry_run:
            rendered = self._copy_statement(
                source, staging, mapping, keys, last, None, order, limit,
                source_filter=copy.source_filter,
            ).to_sql()
            executed.append(rendered)
            return last
        while True:
            probe = self._probe_statement(
                source, keys, last, order, limit, source_filter=copy.source_filter
            )
            sql, params = probe.to_sql()
            rows = (
                await self._query_async(sql, params)
            ).data or []
            if not rows:
                break
            row = rows[-1]
            upper = tuple(row.values()) if isinstance(row, dict) else tuple(row)
            statement = self._copy_statement(
                source, staging, mapping, keys, last, upper, order, limit,
                source_filter=copy.source_filter,
            )
            rendered = statement.to_sql()
            await self._execute_dml_async(*rendered)
            executed.append(rendered)
            self.checkpoint_store.save(key, upper)
            last = upper
        return last

    async def _validate_async(
        self, plan: ReshapePlan, *, dry_run: bool
    ) -> ReshapePhaseResult:
        statements: List[Any] = []
        for copy in plan.copies:
            statements.extend(copy.validation)
        counts_checked = False
        if self.verify_counts and plan.mode is ReshapeMode.RESHAPE and not plan.is_native:
            statements.append(self._count_statement(plan.request.sources[0]))
            statements.append(self._count_statement(plan.staging_table(0)))
            counts_checked = True
        if not statements:
            return ReshapePhaseResult(ReshapePhase.VALIDATE, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        try:
            counts: List[int] = []
            for statement in statements:
                rendered = statement.to_sql()
                if dry_run:
                    executed.append(rendered)
                    continue
                data = (await self._query_async(*rendered)).data
                executed.append(rendered)
                if counts_checked:
                    rows = data or ()
                    if not rows:
                        counts.append(0)
                    else:
                        row = rows[0]
                        counts.append(
                            int(next(iter(row.values())))
                            if isinstance(row, dict)
                            else int(row[0])
                        )
            if counts_checked and not dry_run and counts and counts[0] != counts[-1]:
                return ReshapePhaseResult(
                    ReshapePhase.VALIDATE,
                    ReshapePhaseStatus.FAILED,
                    executed=tuple(executed),
                    error=(
                        f"row count mismatch before swap: source={counts[0]} "
                        f"staging={counts[-1]}"
                    ),
                )
        except Exception as exc:
            return ReshapePhaseResult(
                ReshapePhase.VALIDATE,
                ReshapePhaseStatus.FAILED,
                executed=tuple(executed),
                error=str(exc),
            )
        return ReshapePhaseResult(
            ReshapePhase.VALIDATE, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    async def _swap_async(self, plan: ReshapePlan, *, dry_run: bool):
        executed: List[Tuple[str, Any]] = []
        applied = 0
        for swap in plan.swaps:
            try:
                for statement in swap.statements:
                    rendered = statement.to_sql()
                    if not dry_run:
                        await self._execute_ddl_async(*rendered)
                    executed.append(rendered)
            except Exception as exc:
                undone = await self._undo_swaps_async(
                    plan, applied, executed, dry_run=dry_run
                )
                detail = f"{exc}"
                if undone:
                    detail += f"; attempted {undone} rollback statement(s)"
                else:
                    detail += "; no rollback statement was available"
                return (
                    ReshapePhaseResult(
                        ReshapePhase.SWAP,
                        ReshapePhaseStatus.FAILED,
                        executed=tuple(executed),
                        error=detail,
                    ),
                    applied,
                )
            applied += 1
        return (
            ReshapePhaseResult(
                ReshapePhase.SWAP, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
            ),
            applied,
        )

    async def _undo_swaps_async(
        self,
        plan: ReshapePlan,
        applied: int,
        executed: List[Tuple[str, Any]],
        *,
        dry_run: bool,
    ) -> int:
        undone = 0
        for swap in reversed(plan.swaps[:applied]):
            for statement in swap.rollback_statements:
                try:
                    rendered = statement.to_sql()
                    if not dry_run:
                        await self._execute_ddl_async(*rendered)
                    executed.append(rendered)
                    undone += 1
                except Exception:
                    return undone
        return undone

    async def _post_swap_async(
        self, plan: ReshapePlan, *, dry_run: bool
    ) -> ReshapePhaseResult:
        statements: List[Any] = [
            step.statement for step in plan.steps(ReshapeStepRole.POST_SWAP)
        ]
        for copy in plan.copies:
            statements.extend(copy.post_copy_statements)
        if not statements:
            return ReshapePhaseResult(ReshapePhase.POST_SWAP, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        try:
            for statement in statements:
                rendered = statement.to_sql()
                if not dry_run:
                    await self._execute_ddl_async(*rendered)
                executed.append(rendered)
        except Exception as exc:
            undone = await self._undo_swaps_async(
                plan, len(plan.swaps), executed, dry_run=dry_run
            )
            detail = f"{exc}"
            if undone:
                detail += f"; swapped names were restored with {undone} rollback statement(s)"
            else:
                detail += "; the swap could not be reversed and the names stay swapped"
            return ReshapePhaseResult(
                ReshapePhase.POST_SWAP,
                ReshapePhaseStatus.FAILED,
                executed=tuple(executed),
                error=detail,
            )
        return ReshapePhaseResult(
            ReshapePhase.POST_SWAP, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    async def _cleanup_async(self, plan: ReshapePlan, *, dry_run: bool) -> ReshapePhaseResult:
        statements: List[Any] = [
            step.statement for step in plan.steps(ReshapeStepRole.CLEANUP)
        ]
        if self.drop_backups and not plan.is_native:
            from ..backend.expression.statements import DropTableStatement

            for position in range(len(plan.request.backup_names)):
                statements.append(
                    DropTableStatement(
                        self.dialect,
                        plan.backup_table(position),
                        if_exists=self.dialect.supports_if_exists_table(),
                    )
                )
        if not statements:
            return ReshapePhaseResult(ReshapePhase.CLEANUP, ReshapePhaseStatus.SKIPPED)
        return await self._run_statements_async(
            ReshapePhase.CLEANUP, tuple(statements), dry_run=dry_run
        )

    async def _run_statements_async(
        self, phase: ReshapePhase, statements: Tuple[Any, ...], *, dry_run: bool
    ) -> ReshapePhaseResult:
        if not statements:
            return ReshapePhaseResult(phase, ReshapePhaseStatus.SKIPPED)
        executed: List[Tuple[str, Any]] = []
        for statement in statements:
            try:
                rendered = statement.to_sql()
                if not dry_run:
                    await self._execute_ddl_async(*rendered)
                executed.append(rendered)
            except Exception as exc:
                return ReshapePhaseResult(
                    phase,
                    ReshapePhaseStatus.FAILED,
                    executed=tuple(executed),
                    error=str(exc),
                )
        return ReshapePhaseResult(
            phase, ReshapePhaseStatus.COMPLETED, executed=tuple(executed)
        )

    async def _execute_ddl_async(self, sql: str, params: Any) -> Any:
        return await self.backend.execute(
            sql, params, options=self._options(statement_type="DDL")
        )

    async def _execute_dml_async(self, sql: str, params: Any) -> Any:
        return await self.backend.execute(
            sql, params, options=self._options(statement_type="DML")
        )

    async def _query_async(self, sql: str, params: Any) -> Any:
        return await self.backend.execute(
            sql, params, options=self._options(statement_type="DQL")
        )
