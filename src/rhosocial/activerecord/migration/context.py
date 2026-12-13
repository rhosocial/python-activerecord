# src/rhosocial/activerecord/migration/context.py
"""Execution context passed to a user migration's ``up(ctx)`` / ``down(ctx)``.

The context is the bridge between a migration and the backend: it exposes the
backend-suggestion "how-to" answers as ordinary methods, and a single
``apply()`` that either executes the expressions (real run) or only renders them
(dry run). It never touches the backend migration runtime system.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence, Tuple, TYPE_CHECKING

from ..backend.dialect.partition_capability import PartitionCapability
from .errors import IrreversibleMigrationError
from .manager import TableMigrationManager
from .core import DEFAULT_DIRECTION

if TYPE_CHECKING:  # pragma: no cover
    from ..backend.base import StorageBackend
    from ..backend.expression.bases import BaseExpression
    from ..backend.suggestion.definitions import (
        ColumnReorderSuggestion,
        PartitionRequest,
        PartitionSchemeChangeSuggestion,
        PartitionSuggestionResolution,
        TableConstraintChangeSuggestion,
        TableIndexChangeSuggestion,
    )
    from ..backend.suggestion.definitions.change_plan import SuggestionPoint
    from .outcome import PartitionChangeOutcome, SchemaChangeOutcome
    from .schema_change import ChangePlan, ResolvedSuggestion, SuggestionResolution


class _SuggestionMixin:
    """Backend-suggestion accessors, shared by sync and async contexts.

    ``suggest_partition_maintenance`` reads the backend answer's expression
    chain. Returns ``None`` when the backend has no actionable answer (no
    protocol, absorbed, no action, or refused) -- the historical convenience
    behaviour; ``apply`` ignores ``None``.

    ``suggest_partition_maintenance_raw`` returns the resolution-layer value:
    whether the dialect implements the protocol at all, plus the answer it gave.

    The four ``suggest_*`` change accessors return a ``ResolvedSuggestion``:
    a tri-state answer (actions / explicit unsupported / no answer / missing
    protocol) that never collapses ``False`` into ``None``.
    """

    def _suggestion_target(self):
        """The object carrying partition-suggestion protocols.

        Suggestion protocols live on the dialect, but a lightweight backend
        double in tests may carry them directly. Prefer the dialect when the
        backend exposes one; fall back to the backend itself otherwise.
        """
        return getattr(self.backend, "dialect", self.backend)

    def suggest_partition_maintenance(
        self, request: "PartitionRequest"
    ) -> Optional[List["BaseExpression"]]:
        return TableMigrationManager.partition_suggestion_operations(
            self._suggestion_target(), request
        )

    def suggest_partition_maintenance_raw(
        self, request: "PartitionRequest"
    ) -> "PartitionSuggestionResolution":
        return TableMigrationManager.partition_suggestion_outcome(
            self._suggestion_target(), request
        )

    def _change_suggestion(self, point: "SuggestionPoint") -> "ResolvedSuggestion":
        """Consume one frozen change point against the suggestion target."""
        from .schema_change import resolve_point

        return resolve_point(point, self._suggestion_target())

    def suggest_column_reorder(self, point: "ColumnReorderSuggestion") -> "ResolvedSuggestion":
        return self._change_suggestion(point)

    def suggest_table_constraint_change(
        self, point: "TableConstraintChangeSuggestion"
    ) -> "ResolvedSuggestion":
        return self._change_suggestion(point)

    def suggest_table_index_change(
        self, point: "TableIndexChangeSuggestion"
    ) -> "ResolvedSuggestion":
        return self._change_suggestion(point)

    def suggest_partition_scheme_change(
        self, point: "PartitionSchemeChangeSuggestion"
    ) -> "ResolvedSuggestion":
        return self._change_suggestion(point)


class _ContextBase(_SuggestionMixin):
    def __init__(
        self,
        backend: "StorageBackend",
        *,
        direction: str = DEFAULT_DIRECTION,
        version: str = "",
        dry_run: bool = False,
        phase_store: Optional[Any] = None,
        irreversible_confirmed: bool = False,
    ):
        self.backend = backend
        self.direction = direction
        self.version = version
        self.dry_run = dry_run
        self.phase_store = phase_store
        self.irreversible_confirmed = irreversible_confirmed
        self.dry_run_sql: List[tuple] = []

    def mark_irreversible(self, reason: str = "") -> None:
        """Declare that what follows cannot be undone.

        Raises :class:`IrreversibleMigrationError` unless this run was
        explicitly confirmed.  Call it before the irreversible work -- the
        runner treats any occurrence, however deep in the migration's logic,
        as the same warning.
        """
        if not self.irreversible_confirmed:
            raise IrreversibleMigrationError(reason)

    @property
    def is_up(self) -> bool:
        return self.direction == "up"

    @property
    def is_down(self) -> bool:
        return self.direction == "down"

    def _render(self, expressions: Sequence[Any]) -> List[tuple]:
        rendered = []
        for expr in expressions:
            if expr is None:
                continue
            sql, params = expr.to_sql()
            rendered.append((sql, params))
        return rendered

    def plan_changes(self, old_model: Any, new_model: Any) -> Any:
        """Plan the schema change from *old_model* to *new_model*.

        Returns a ``ChangePlan`` whose ``statements`` are the backend's ALTER
        payload, ready for :meth:`apply`::

            ctx.apply(*ctx.plan_changes(User20261124, User).statements)

        Every refusal the backend reported is listed in ``plan.unresolved``;
        the caller refuses the chain instead of applying half of it.
        """
        from .schema_change import plan_changes as _plan

        return _plan(old_model, new_model, self._suggestion_target())

    def resolve_suggestions(self, plan: "ChangePlan") -> "SuggestionResolution":
        """Explicitly resolve *plan*'s frozen suggestion points.

        Retained for callers of the older point API. ``plan_changes`` now
        resolves the backend's ALTER steps itself, so a plan built by it has
        no points left; this call is a no-op for such a plan.
        """
        from .schema_change import resolve_suggestions as _resolve

        return _resolve(plan, self._suggestion_target())

    # -- User-facing planning -------------------------------------------------

    def plan_schema_change(self, old_model: Any, new_model: Any) -> "SchemaChangeOutcome":
        """Plan a model-declaration change and collect its unresolved entries.

        The returned outcome carries the executable chain plus every step the
        backend planned but this layer could not materialise. ``is_complete``
        answers whether the chain may run as a whole.
        """
        from .outcome import SchemaChangeOutcome

        plan = self.plan_changes(old_model, new_model)
        return SchemaChangeOutcome(
            statements=tuple(plan.statements),
            unresolved=tuple(plan.unresolved),
        )

    def _partition_capability(self) -> PartitionCapability:
        """Derive the three-way capability from the dialect's own probes.

        ``supports_automatic_partitioning()`` answers ``AUTOMATIC`` first (there
        is no partition DDL to target), then ``supports_table_partitioning()``
        answers ``NATIVE``/``UNSUPPORTED``. A target exposing neither probe is
        ``UNSUPPORTED`` so no DDL is ever invented for an unknown backend.
        """
        target = self._suggestion_target()
        automatic = getattr(target, "supports_automatic_partitioning", None)
        if callable(automatic) and automatic() is True:
            return PartitionCapability.AUTOMATIC
        supports = getattr(target, "supports_table_partitioning", None)
        if callable(supports) and supports() is True:
            return PartitionCapability.NATIVE
        return PartitionCapability.UNSUPPORTED

    def plan_partition_change(
        self, operation: Any, request: "PartitionRequest"
    ) -> "PartitionChangeOutcome":
        """Plan one partition-maintenance operation without fabricating DDL.

        The dialect's capability is derived **first**. ``AUTOMATIC``
        (engine-managed storage) and ``UNSUPPORTED`` (no partitioning) return an
        outcome with ``applicable=False`` and no suggestion is called. For
        ``NATIVE`` the single family protocol is consulted once; a missing
        protocol yields ``implemented=False``. The backend's answer is carried
        through unchanged for a planner to inspect or apply.
        """
        from ..backend.suggestion.definitions import PartitionOperation
        from .outcome import PartitionChangeOutcome

        operation = PartitionOperation(operation)
        if request.operation is not operation:
            raise ValueError(
                f"partition change operation {operation!r} does not match the "
                f"request operation {request.operation!r}"
            )

        capability = self._partition_capability()
        if capability is not PartitionCapability.NATIVE:
            return PartitionChangeOutcome(
                capability=capability,
                operation=operation,
                applicable=False,
                implemented=False,
            )

        resolution = self.suggest_partition_maintenance_raw(request)
        return PartitionChangeOutcome(
            capability=capability,
            operation=operation,
            applicable=True,
            implemented=resolution.implemented,
            answer=resolution.answer,
        )

    # -- Shared guard for applying an outcome ---------------------------------

    def _prepare_change(
        self,
        outcome: Any,
        *,
        allow_incomplete: bool,
        authorized_destructive: bool,
    ) -> Tuple[List[Any], List[tuple]]:
        """Validate an outcome and return ``(statements, rendered)``.

        Shared by sync and async contexts. It applies only what the outcome
        contains — never the originating ``plan`` or any extra expressions —
        and checks completeness before rendering. Incomplete outcomes,
        destructive statements and multi-action statements are refused here as
        a last-line, backend-neutral safety net.
        """
        from .outcome import PartitionChangeOutcome, SchemaChangeOutcome

        if isinstance(outcome, SchemaChangeOutcome):
            if not outcome.is_complete and not allow_incomplete:
                raise ValueError(
                    "incomplete schema change outcome; pass allow_incomplete=True "
                    "to apply only the resolved statements:\n" + outcome.report()
                )
            statements = [expr for expr in outcome.statements if expr is not None]
        elif isinstance(outcome, PartitionChangeOutcome):
            if not outcome.is_complete and not allow_incomplete:
                raise ValueError(
                    "incomplete partition change outcome; pass "
                    "allow_incomplete=True to skip it:\n" + outcome.report()
                )
            statements = [expr for expr in outcome.operations if expr is not None]
        else:
            raise TypeError(f"unsupported change outcome type: {type(outcome).__name__}")

        # The 1:1 SQL rule is unconditional: no opt-in bundles several actions.
        for expr in statements:
            actions = getattr(expr, "actions", None)
            if isinstance(actions, (list, tuple)) and len(actions) > 1:
                raise ValueError(
                    f"{type(expr).__name__} carries {len(actions)} actions; "
                    "one expression must map to exactly one action."
                )

        rendered = self._render(statements)
        if not authorized_destructive:
            refusals = self._change_chain_refusals(statements)
            if refusals:
                raise ValueError(
                    "; ".join(refusals) + "; pass authorized_destructive=True to allow it."
                )
        return statements, rendered

    def _change_chain_refusals(self, statements: Sequence[Any]) -> List[str]:
        """Ask the dialect why this chain is unsafe; structural, never textual.

        ``change_chain_refusals`` is the backend's own vocabulary: core declares
        the default (the core statement kinds that destroy data) and each
        backend adds its proprietary ones. The context therefore never inspects
        SQL text and never guesses at a statement's meaning from its spelling.
        """
        target = self._suggestion_target()
        classify = getattr(target, "change_chain_refusals", None)
        if callable(classify):
            return list(classify(statements))
        # A backend double that carries no classification answers with the
        # core default, so the guard still works against test doubles.
        from ..backend.dialect.base import default_change_chain_refusals

        return default_change_chain_refusals(statements)

    def _execute_rendered(self, rendered: List[tuple]) -> int:
        """Execute or record already-rendered statements (sync)."""
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        if self.dry_run:
            self.dry_run_sql.extend(rendered)
            return len(rendered)
        options = ExecutionOptions(stmt_type=StatementType.DDL)
        for sql, params in rendered:
            self.backend.execute(sql, params, options=options)
        return len(rendered)

    async def _execute_rendered_async(self, rendered: List[tuple]) -> int:
        """Execute or record already-rendered statements (async)."""
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        if self.dry_run:
            self.dry_run_sql.extend(rendered)
            return len(rendered)
        options = ExecutionOptions(stmt_type=StatementType.DDL)
        for sql, params in rendered:
            await self.backend.execute(sql, params, options=options)
        return len(rendered)


class MigrationContext(_ContextBase):
    """Synchronous migration context."""

    def apply(self, *expressions: Any) -> int:
        """Execute expressions, or only render them under dry-run.

        Accepts a single list/tuple (so a suggestion's result can be passed
        directly), or individual expressions. ``None`` entries are ignored.
        Returns the number of statements applied/rendered.
        """
        flat: List[Any] = []
        for expr in expressions:
            if isinstance(expr, (list, tuple)):
                flat.extend(e for e in expr if e is not None)
            elif expr is not None:
                flat.append(expr)
        return self._execute_rendered(self._render(flat))

    def apply_change(
        self,
        outcome: Any,
        *,
        allow_incomplete: bool = False,
        authorized_destructive: bool = False,
    ) -> int:
        """Apply only the executable chain carried by *outcome*.

        Refuses incomplete outcomes, destructive DDL and multi-action
        statements unless the matching explicit opt-in is passed. See
        :meth:`_prepare_change` for the shared guard.
        """
        _, rendered = self._prepare_change(
            outcome,
            allow_incomplete=allow_incomplete,
            authorized_destructive=authorized_destructive,
        )
        return self._execute_rendered(rendered)

    def apply_plan(self, plan: Any, *, dry_run: Optional[bool] = None) -> Any:
        """Apply one table DDL plan with the backend's own failure policy.

        This is the same executor ``Model.create_table`` / ``drop_table`` use:
        an ``ATOMIC`` chain joins the backend's transaction, and a chain that
        cannot roll back stops at the failure and reports what was applied.
        ``dry_run`` defaults to the context's setting.
        """
        from ..base.ddl_execution import TableDDLExecutor

        effective = self.dry_run if dry_run is None else dry_run
        result = TableDDLExecutor(self.backend).execute(plan, dry_run=effective)
        if effective:
            self.dry_run_sql.extend(result.executed)
        return result

    def plan_reshape(self, request: Any) -> Any:
        """Ask the backend how to reshape, without running anything."""
        from .reshape import ReshapeExecutor

        return ReshapeExecutor(self.backend).plan(request)

    def reshape(self, request: Any, *, dry_run: Optional[bool] = None) -> Any:
        """Run one table reshape and return its phase report.

        The context only supplies the backend and the dry-run switch; the
        phase order, batching and failure handling belong to the executor.
        Under dry-run every statement is rendered into ``dry_run_sql`` and the
        database is untouched.
        """
        from .reshape import ReshapeExecutor

        effective = self.dry_run if dry_run is None else dry_run
        result = ReshapeExecutor(
            self.backend, phase_store=self.phase_store, version=self.version
        ).reshape(request, dry_run=effective)
        if effective:
            self.dry_run_sql.extend(result.rendered())
        return result


class AsyncMigrationContext(_ContextBase):
    """Asynchronous migration context (parity with MigrationContext)."""

    async def apply(self, *expressions: Any) -> int:
        flat: List[Any] = []
        for expr in expressions:
            if isinstance(expr, (list, tuple)):
                flat.extend(e for e in expr if e is not None)
            elif expr is not None:
                flat.append(expr)
        return await self._execute_rendered_async(self._render(flat))

    async def apply_change(
        self,
        outcome: Any,
        *,
        allow_incomplete: bool = False,
        authorized_destructive: bool = False,
    ) -> int:
        """Async parity of :meth:`MigrationContext.apply_change`."""
        _, rendered = self._prepare_change(
            outcome,
            allow_incomplete=allow_incomplete,
            authorized_destructive=authorized_destructive,
        )
        return await self._execute_rendered_async(rendered)

    async def apply_plan(self, plan: Any, *, dry_run: Optional[bool] = None) -> Any:
        """Apply one table DDL plan asynchronously, with the backend's policy."""
        from ..base.ddl_execution import AsyncTableDDLExecutor

        effective = self.dry_run if dry_run is None else dry_run
        result = await AsyncTableDDLExecutor(self.backend).execute(plan, dry_run=effective)
        if effective:
            self.dry_run_sql.extend(result.executed)
        return result

    def plan_reshape(self, request: Any) -> Any:
        """Ask the backend how to reshape, without running anything."""
        from .reshape import AsyncReshapeExecutor

        return AsyncReshapeExecutor(self.backend).plan(request)

    async def reshape(self, request: Any, *, dry_run: Optional[bool] = None) -> Any:
        """Async parity of :meth:`MigrationContext.reshape`."""
        from .reshape import AsyncReshapeExecutor

        effective = self.dry_run if dry_run is None else dry_run
        result = await AsyncReshapeExecutor(
            self.backend, phase_store=self.phase_store, version=self.version
        ).reshape(request, dry_run=effective)
        if effective:
            self.dry_run_sql.extend(result.rendered())
        return result
