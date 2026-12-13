# src/rhosocial/activerecord/migration/record.py
"""Version records for the ActiveRecord-layer migration runner.

Records are AR-side state (not the backend migration system's records). The
default store is in-memory; applications may supply their own strategy.
:class:`DatabaseMigrationRecordStore` persists the same entries in the
database through the dialect's own DDL/DML expressions, so no backend is
special-cased, and it also keeps per-phase reshape progress.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, List, Optional, Protocol, Tuple, runtime_checkable


@dataclass(frozen=True)
class MigrationRecord:
    version: str
    direction: str
    applied_at: datetime
    success: bool = True
    error_message: Optional[str] = None


@dataclass(frozen=True)
class MigrationPhaseRecord:
    """One phase of one migration attempt, as persisted.

    ``checkpoint`` is the encoded copy key (see :func:`encode_checkpoint`),
    ``staging`` / ``backup`` name the shadow and saved tables, and ``status``
    is a free word the reshape executor owns (pending, completed, failed, ...).
    """

    version: str
    phase: str
    status: str
    target: Optional[str] = None
    checkpoint: Optional[str] = None
    staging: Optional[str] = None
    backup: Optional[str] = None
    error_message: Optional[str] = None
    recorded_at: Optional[datetime] = None


def _encode_value(value: Any) -> dict:
    """One checkpoint value as a JSON-safe tagged object."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return {"kind": type(value).__name__, "value": value}
    if isinstance(value, datetime):
        return {"kind": "datetime", "value": value.isoformat()}
    if isinstance(value, Decimal):
        return {"kind": "decimal", "value": str(value)}
    if isinstance(value, (bytes, bytearray)):
        return {
            "kind": "bytes",
            "value": base64.b64encode(bytes(value)).decode("ascii"),
        }
    return {"kind": "str", "value": str(value)}


def _decode_value(item: dict) -> Any:
    kind = item.get("kind")
    value = item.get("value")
    if kind == "datetime":
        return datetime.fromisoformat(value)
    if kind == "decimal":
        return Decimal(value)
    if kind == "bytes":
        return base64.b64decode(value)
    if kind == "tuple":
        return tuple(value)
    if kind == "NoneType":
        return None
    if kind == "bool":
        return bool(value)
    return value


def encode_checkpoint(values: Optional[Tuple[Any, ...]]) -> Optional[str]:
    """Encode a chunk key so it survives a database round trip with its types."""
    if values is None:
        return None
    return json.dumps([_encode_value(value) for value in values])


def decode_checkpoint(text: Optional[str]) -> Optional[Tuple[Any, ...]]:
    """Decode a checkpoint written by :func:`encode_checkpoint`."""
    if not text:
        return None
    return tuple(_decode_value(item) for item in json.loads(text))


@runtime_checkable
class MigrationRecordStore(Protocol):
    def get_applied(self) -> List[str]: ...

    def record(self, entry: MigrationRecord) -> None: ...

    def is_applied(self, version: str) -> bool: ...


@runtime_checkable
class MigrationPhaseStore(Protocol):
    """Where the reshape executor's phase outcomes are persisted."""

    def record_phase(self, entry: MigrationPhaseRecord) -> None: ...

    def get_phases(self, version: str) -> List[MigrationPhaseRecord]: ...


@runtime_checkable
class AsyncMigrationRecordStore(Protocol):
    """An awaitable record store, for a migration running on an async backend."""

    async def aget_applied(self) -> List[str]: ...

    async def arecord(self, entry: MigrationRecord) -> None: ...

    async def ais_applied(self, version: str) -> bool: ...


@runtime_checkable
class AsyncMigrationPhaseStore(Protocol):
    async def arecord_phase(self, entry: MigrationPhaseRecord) -> None: ...

    async def aget_phases(self, version: str) -> List[MigrationPhaseRecord]: ...


class InMemoryMigrationRecordStore:
    """Default record store; applied = successful UP minus successful DOWN."""

    def __init__(self) -> None:
        self._entries: List[MigrationRecord] = []

    def get_applied(self) -> List[str]:
        applied: List[str] = []
        for entry in self._entries:
            if not entry.success:
                continue
            if entry.direction == "up" and entry.version not in applied:
                applied.append(entry.version)
            elif entry.direction == "down" and entry.version in applied:
                applied.remove(entry.version)
        return applied

    def record(self, entry: MigrationRecord) -> None:
        self._entries.append(entry)

    def is_applied(self, version: str) -> bool:
        return version in self.get_applied()


class FileMigrationRecordStore(InMemoryMigrationRecordStore):
    """A migration journal kept in a file, for version-controlled state.

    The file holds one entry per attempt in order, exactly like the in-memory
    store, so an applied version is derived the same way.  Commit it with the
    release (or keep it in the release artifact) and the migration head travels
    with the code instead of living in a database table.
    """

    def __init__(self, path: Any) -> None:
        super().__init__()
        self.path = Path(path)
        self._entries = self._read()

    def _read(self) -> List[MigrationRecord]:
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        return [
            MigrationRecord(
                version=item["version"],
                direction=item["direction"],
                applied_at=datetime.fromisoformat(item["applied_at"]),
                success=item.get("success", True),
                error_message=item.get("error_message"),
            )
            for item in data
        ]

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "version": entry.version,
                "direction": entry.direction,
                "applied_at": entry.applied_at.isoformat(),
                "success": entry.success,
                "error_message": entry.error_message,
            }
            for entry in self._entries
        ]
        self.path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def record(self, entry: MigrationRecord) -> None:
        super().record(entry)
        self._write()


class DatabaseMigrationRecordStore:
    """A record store persisted in the database.

    Both tables are created on first use (unless the caller says otherwise)
    from core ``CreateTableStatement`` expressions, and every read and write is
    a core expression rendered by the dialect -- there is no raw SQL and no
    backend name in this class.  Table names and the schema are configurable so
    an application can place them in its own namespace.

    The store is a synchronous store: it drives a synchronous backend.  An
    async migration uses :class:`AsyncDatabaseMigrationRecordStore`.
    """

    RECORD_COLUMNS: Tuple[str, ...] = (
        "version",
        "direction",
        "applied_at",
        "success",
        "error_message",
    )
    PHASE_COLUMNS: Tuple[str, ...] = (
        "version",
        "phase",
        "status",
        "target",
        "checkpoint",
        "staging",
        "backup",
        "error_message",
        "recorded_at",
    )

    def __init__(
        self,
        backend: Any,
        *,
        records_table: str = "rhosocial_migration_records",
        phases_table: str = "rhosocial_migration_phases",
        schema: Optional[str] = None,
        create: bool = True,
    ) -> None:
        self.backend = backend
        self.records_table = records_table
        self.phases_table = phases_table
        self.schema = schema
        if create:
            self.ensure_tables()

    @property
    def dialect(self) -> Any:
        return self.backend.dialect

    def _table(self, name: str) -> Any:
        from ..backend.expression.objects import Table

        return Table(self.dialect, name, schema_name=self.schema)

    def ensure_tables(self) -> None:
        """Create the record and phase tables if they do not exist yet."""
        from ..backend.expression.statements import ColumnDefinition, CreateTableStatement
        from ..backend.expression.types import TextType

        if_not_exists = bool(
            getattr(self.dialect, "supports_if_not_exists_table", lambda: False)()
        )
        for name, columns in (
            (self.records_table, self.RECORD_COLUMNS),
            (self.phases_table, self.PHASE_COLUMNS),
        ):
            if not if_not_exists and self.backend.introspector.table_exists(name, self.schema):
                continue
            statement = CreateTableStatement(
                self.dialect,
                self._table(name),
                tuple(
                    ColumnDefinition(self.dialect, column, TextType(self.dialect))
                    for column in columns
                ),
                if_not_exists=if_not_exists,
            )
            self._execute(statement, "DDL")
            # A cached "missing" must not survive the table it describes.
            self.backend.introspector.invalidate_cache()

    def _execute(self, statement: Any, statement_type: str) -> Any:
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        sql, params = statement.to_sql()
        return self.backend.execute(
            sql,
            params,
            options=ExecutionOptions(stmt_type=getattr(StatementType, statement_type)),
        )

    def _read(self, table: str, columns: Tuple[str, ...], where: Optional[Any] = None) -> List[dict]:
        from ..backend.expression import (
            Column,
            NamedRelationRef,
            OrderByClause,
            QueryStatement,
            WhereClause,
        )

        query = QueryStatement(
            self.dialect,
            select=[Column(self.dialect, name) for name in columns],
            from_=NamedRelationRef(self.dialect, self._table(table)),
            where=WhereClause(self.dialect, condition=where) if where is not None else None,
            order_by=OrderByClause(
                self.dialect,
                expressions=[(Column(self.dialect, columns[-1]), "ASC")],
            ),
        )
        rows = self._execute(query, "DQL").data or []
        return [row if isinstance(row, dict) else dict(zip(columns, row)) for row in rows]

    def _insert(self, table: str, columns: Tuple[str, ...], values: Tuple[Any, ...]) -> None:
        from ..backend.expression import (
            InsertStatement,
            Parameter,
            ValuesSource,
        )

        statement = InsertStatement(
            self.dialect,
            into=self._table(table),
            source=ValuesSource(
                self.dialect,
                [[Parameter(self.dialect, value) for value in values]],
            ),
            columns=list(columns),
        )
        self._execute(statement, "DML")

    def get_applied(self) -> List[str]:
        applied: List[str] = []
        for row in self._read(
            self.records_table, ("version", "direction", "success", "applied_at")
        ):
            if str(row["success"]) not in ("1", "True", "true"):
                continue
            version = row["version"]
            if row["direction"] == "up" and version not in applied:
                applied.append(version)
            elif row["direction"] == "down" and version in applied:
                applied.remove(version)
        return applied

    def record(self, entry: MigrationRecord) -> None:
        self._insert(
            self.records_table,
            self.RECORD_COLUMNS,
            (
                entry.version,
                entry.direction,
                entry.applied_at.isoformat(),
                "1" if entry.success else "0",
                entry.error_message,
            ),
        )

    def is_applied(self, version: str) -> bool:
        return version in self.get_applied()

    def record_phase(self, entry: MigrationPhaseRecord) -> None:
        self._insert(
            self.phases_table,
            self.PHASE_COLUMNS,
            (
                entry.version,
                entry.phase,
                entry.status,
                entry.target,
                entry.checkpoint,
                entry.staging,
                entry.backup,
                entry.error_message,
                (entry.recorded_at or datetime.now()).isoformat(),
            ),
        )

    def get_phases(self, version: str) -> List[MigrationPhaseRecord]:
        from ..backend.expression.predicates import ComparisonPredicate
        from ..backend.expression import Column, Parameter

        rows = self._read(
            self.phases_table,
            self.PHASE_COLUMNS,
            ComparisonPredicate(
                self.dialect,
                "eq",
                Column(self.dialect, "version"),
                Parameter(self.dialect, version),
            ),
        )
        return [
            MigrationPhaseRecord(
                version=row["version"],
                phase=row["phase"],
                status=row["status"],
                target=row["target"],
                checkpoint=row["checkpoint"],
                staging=row["staging"],
                backup=row["backup"],
                error_message=row["error_message"],
                recorded_at=(
                    datetime.fromisoformat(row["recorded_at"])
                    if row["recorded_at"]
                    else None
                ),
            )
            for row in rows
        ]


class AsyncDatabaseMigrationRecordStore(DatabaseMigrationRecordStore):
    """Database-backed store for a migration running on an async backend.

    Statement construction is inherited; only the execution is awaited.  The
    constructor does not touch the database: call :meth:`aensure_tables`
    (the async runner does) before the first read or write.
    """

    def __init__(
        self,
        backend: Any,
        *,
        records_table: str = "rhosocial_migration_records",
        phases_table: str = "rhosocial_migration_phases",
        schema: Optional[str] = None,
    ) -> None:
        self.backend = backend
        self.records_table = records_table
        self.phases_table = phases_table
        self.schema = schema

    async def _aexecute(self, statement: Any, statement_type: str) -> Any:
        from ..backend.options import ExecutionOptions
        from ..backend.schema import StatementType

        sql, params = statement.to_sql()
        return await self.backend.execute(
            sql,
            params,
            options=ExecutionOptions(stmt_type=getattr(StatementType, statement_type)),
        )

    async def aensure_tables(self) -> None:
        from ..backend.expression.statements import ColumnDefinition, CreateTableStatement
        from ..backend.expression.types import TextType

        if_not_exists = bool(
            getattr(self.dialect, "supports_if_not_exists_table", lambda: False)()
        )
        for name, columns in (
            (self.records_table, self.RECORD_COLUMNS),
            (self.phases_table, self.PHASE_COLUMNS),
        ):
            if not if_not_exists and await self.backend.introspector.table_exists(
                name, self.schema
            ):
                continue
            statement = CreateTableStatement(
                self.dialect,
                self._table(name),
                tuple(
                    ColumnDefinition(self.dialect, column, TextType(self.dialect))
                    for column in columns
                ),
                if_not_exists=if_not_exists,
            )
            await self._aexecute(statement, "DDL")
            self.backend.introspector.invalidate_cache()

    async def aget_applied(self) -> List[str]:
        applied: List[str] = []
        for row in await self._aread(
            self.records_table, ("version", "direction", "success", "applied_at")
        ):
            if str(row["success"]) not in ("1", "True", "true"):
                continue
            version = row["version"]
            if row["direction"] == "up" and version not in applied:
                applied.append(version)
            elif row["direction"] == "down" and version in applied:
                applied.remove(version)
        return applied

    async def arecord(self, entry: MigrationRecord) -> None:
        from ..backend.expression import InsertStatement, Parameter, ValuesSource

        statement = InsertStatement(
            self.dialect,
            into=self._table(self.records_table),
            source=ValuesSource(
                self.dialect,
                [
                    [
                        Parameter(self.dialect, entry.version),
                        Parameter(self.dialect, entry.direction),
                        Parameter(self.dialect, entry.applied_at.isoformat()),
                        Parameter(self.dialect, "1" if entry.success else "0"),
                        Parameter(self.dialect, entry.error_message),
                    ]
                ],
            ),
            columns=list(self.RECORD_COLUMNS),
        )
        await self._aexecute(statement, "DML")

    async def ais_applied(self, version: str) -> bool:
        return version in await self.aget_applied()

    async def _aread(
        self, table: str, columns: Tuple[str, ...], where: Optional[Any] = None
    ) -> List[dict]:
        from ..backend.expression import (
            Column,
            NamedRelationRef,
            OrderByClause,
            QueryStatement,
            WhereClause,
        )

        query = QueryStatement(
            self.dialect,
            select=[Column(self.dialect, name) for name in columns],
            from_=NamedRelationRef(self.dialect, self._table(table)),
            where=WhereClause(self.dialect, condition=where) if where is not None else None,
            order_by=OrderByClause(
                self.dialect,
                expressions=[(Column(self.dialect, columns[-1]), "ASC")],
            ),
        )
        rows = (await self._aexecute(query, "DQL")).data or []
        return [row if isinstance(row, dict) else dict(zip(columns, row)) for row in rows]

    async def arecord_phase(self, entry: MigrationPhaseRecord) -> None:
        from ..backend.expression import InsertStatement, Parameter, ValuesSource

        statement = InsertStatement(
            self.dialect,
            into=self._table(self.phases_table),
            source=ValuesSource(
                self.dialect,
                [
                    [
                        Parameter(self.dialect, entry.version),
                        Parameter(self.dialect, entry.phase),
                        Parameter(self.dialect, entry.status),
                        Parameter(self.dialect, entry.target),
                        Parameter(self.dialect, entry.checkpoint),
                        Parameter(self.dialect, entry.staging),
                        Parameter(self.dialect, entry.backup),
                        Parameter(self.dialect, entry.error_message),
                        Parameter(
                            self.dialect,
                            (entry.recorded_at or datetime.now()).isoformat(),
                        ),
                    ]
                ],
            ),
            columns=list(self.PHASE_COLUMNS),
        )
        await self._aexecute(statement, "DML")

    async def aget_phases(self, version: str) -> List[MigrationPhaseRecord]:
        from ..backend.expression import Column, Parameter
        from ..backend.expression.predicates import ComparisonPredicate

        rows = await self._aread(
            self.phases_table,
            self.PHASE_COLUMNS,
            ComparisonPredicate(
                self.dialect,
                "eq",
                Column(self.dialect, "version"),
                Parameter(self.dialect, version),
            ),
        )
        return [
            MigrationPhaseRecord(
                version=row["version"],
                phase=row["phase"],
                status=row["status"],
                target=row["target"],
                checkpoint=row["checkpoint"],
                staging=row["staging"],
                backup=row["backup"],
                error_message=row["error_message"],
                recorded_at=(
                    datetime.fromisoformat(row["recorded_at"])
                    if row["recorded_at"]
                    else None
                ),
            )
            for row in rows
        ]
