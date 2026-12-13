# src/rhosocial/activerecord/migration/runner.py
"""ActiveRecord-layer migration runner: order, execute, preview, record.

Owns the management semantics the user's up/down logic does not:
- caller-defined order (UP as given, DOWN reversed);
- dependency validation (must be earlier in the group or already applied);
- duplicate / conflict guards;
- dry-run (render every statement, apply nothing);
- version records via a pluggable store.

Does not use the backend migration runtime system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, List, Optional, Sequence, TYPE_CHECKING

from .context import AsyncMigrationContext, MigrationContext
from .core import AsyncMigration, Migration, DEFAULT_DIRECTION
from .errors import IrreversibleMigrationError
from .record import (
    AsyncDatabaseMigrationRecordStore,
    AsyncMigrationRecordStore,
    DatabaseMigrationRecordStore,
    MigrationPhaseStore,
    MigrationRecord,
    MigrationRecordStore,
)

if TYPE_CHECKING:  # pragma: no cover
    from ..backend.base import StorageBackend


class MigrationError(Exception):
    pass


class MigrationDependencyError(MigrationError):
    pass


class MigrationAlreadyAppliedError(MigrationError):
    pass


class MigrationNotAppliedError(MigrationError):
    pass


class MigrationConfirmationRequired(MigrationError):
    """A migration declared itself irreversible and no confirmation was given.

    ``allow_irreversible`` on the run answers it; nothing was applied by the
    migration that raised the marker.
    """


@dataclass
class MigrationResult:
    version: str
    direction: str
    dry_run: bool
    statements: int
    dry_run_sql: List[tuple] = field(default_factory=list)


@dataclass
class MigrationGroupResult:
    direction: str
    dry_run: bool
    versions: List[str]
    applied: List[str]
    rolled_back: List[str]
    results: List[MigrationResult] = field(default_factory=list)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class _RunnerBase:
    def _ordered(
        self,
        migrations: Sequence[Migration],
        direction: str,
        applied_versions: Sequence[str],
    ) -> List[Migration]:
        """Validate and order *migrations* for *direction* against the state."""
        applied = set(applied_versions)
        head = applied_versions[-1] if applied_versions else ""
        seen = set()
        for m in migrations:
            if m.version in seen:
                raise MigrationError(f"duplicate migration version {m.version!r}")
            seen.add(m.version)
        for i, m in enumerate(migrations):
            if direction == "up":
                if m.version in applied:
                    raise MigrationAlreadyAppliedError(m.version)
                earlier = {x.version for x in migrations[:i]} | applied
                for dep in m.dependencies:
                    if dep not in earlier:
                        raise MigrationDependencyError(
                            f"{m.version} depends on {dep!r}, which is neither earlier nor applied"
                        )
                if m.from_version:
                    previous = migrations[i - 1].version if i else head
                    if m.from_version != previous:
                        raise MigrationDependencyError(
                            f"{m.version} records {m.from_version!r} as its previous "
                            f"state, but the chain reaches it from {previous!r}"
                        )
            else:
                if m.version not in applied:
                    raise MigrationNotAppliedError(m.version)
        return list(reversed(list(migrations))) if direction == "down" else list(migrations)

    def _validate(
        self, migrations: Sequence[Migration], direction: str, store: MigrationRecordStore
    ) -> List[Migration]:
        return self._ordered(migrations, direction, list(store.get_applied()))


class MigrationRunner(_RunnerBase):
    def __init__(self, backend: "StorageBackend"):
        self.backend = backend

    def run(
        self,
        migrations: Sequence[Migration],
        *,
        direction: str = DEFAULT_DIRECTION,
        store: Optional[MigrationRecordStore] = None,
        dry_run: bool = False,
        allow_irreversible: bool = False,
    ) -> MigrationGroupResult:
        store = store or DatabaseMigrationRecordStore(self.backend)
        ordered = self._validate(migrations, direction, store)
        versions = [m.version for m in ordered]
        results: List[MigrationResult] = []
        applied: List[str] = []
        rolled_back: List[str] = []
        for m in ordered:
            fn = m.up if direction == "up" else m.down
            phase_store = store if isinstance(store, MigrationPhaseStore) else None
            if not dry_run and direction == "up" and not allow_irreversible:
                # Probe in dry-run mode first: the marker must be raised before
                # any irreversible work, so the probe applies nothing.
                probe = MigrationContext(
                    self.backend,
                    direction=direction,
                    version=m.version,
                    dry_run=True,
                    phase_store=phase_store,
                )
                try:
                    fn(probe)
                except IrreversibleMigrationError as exc:
                    raise MigrationConfirmationRequired(
                        f"{m.version} is irreversible: {exc.reason or exc}"
                    ) from exc
            ctx = MigrationContext(
                self.backend,
                direction=direction,
                version=m.version,
                dry_run=dry_run,
                phase_store=phase_store,
                irreversible_confirmed=(
                    dry_run or (allow_irreversible and direction == "up")
                ),
            )
            fn(ctx)
            results.append(
                MigrationResult(
                    m.version, direction, dry_run, len(ctx.dry_run_sql), list(ctx.dry_run_sql)
                )
            )
            if dry_run:
                continue
            store.record(MigrationRecord(m.version, direction, _utcnow(), True))
            (applied if direction == "up" else rolled_back).append(m.version)
        return MigrationGroupResult(direction, dry_run, versions, applied, rolled_back, results)


class AsyncMigrationRunner(_RunnerBase):
    def __init__(self, backend: "StorageBackend"):
        self.backend = backend

    async def _avalidate(
        self,
        migrations: Sequence[AsyncMigration],
        direction: str,
        store: Any,
    ) -> List[AsyncMigration]:
        """Validate against an async or sync store, without blocking the loop."""
        if isinstance(store, AsyncMigrationRecordStore):
            applied = list(await store.aget_applied())
        else:
            applied = list(store.get_applied())
        return self._ordered(migrations, direction, applied)

    async def run(
        self,
        migrations: Sequence[AsyncMigration],
        *,
        direction: str = DEFAULT_DIRECTION,
        store: Optional[Any] = None,
        dry_run: bool = False,
        allow_irreversible: bool = False,
    ) -> MigrationGroupResult:
        if store is None:
            store = AsyncDatabaseMigrationRecordStore(self.backend)
            await store.aensure_tables()
        ordered = await self._avalidate(migrations, direction, store)
        versions = [m.version for m in ordered]
        results: List[MigrationResult] = []
        applied: List[str] = []
        rolled_back: List[str] = []
        for m in ordered:
            fn = m.up if direction == "up" else m.down
            phase_store = store if isinstance(store, MigrationPhaseStore) else None
            if not dry_run and direction == "up" and not allow_irreversible:
                probe = AsyncMigrationContext(
                    self.backend,
                    direction=direction,
                    version=m.version,
                    dry_run=True,
                    phase_store=phase_store,
                )
                try:
                    await fn(probe)
                except IrreversibleMigrationError as exc:
                    raise MigrationConfirmationRequired(
                        f"{m.version} is irreversible: {exc.reason or exc}"
                    ) from exc
            ctx = AsyncMigrationContext(
                self.backend,
                direction=direction,
                version=m.version,
                dry_run=dry_run,
                phase_store=phase_store,
                irreversible_confirmed=(
                    dry_run or (allow_irreversible and direction == "up")
                ),
            )
            await fn(ctx)
            results.append(
                MigrationResult(
                    m.version, direction, dry_run, len(ctx.dry_run_sql), list(ctx.dry_run_sql)
                )
            )
            if dry_run:
                continue
            entry = MigrationRecord(m.version, direction, _utcnow(), True)
            if isinstance(store, AsyncMigrationRecordStore):
                await store.arecord(entry)
            else:
                store.record(entry)
            (applied if direction == "up" else rolled_back).append(m.version)
        return MigrationGroupResult(direction, dry_run, versions, applied, rolled_back, results)
