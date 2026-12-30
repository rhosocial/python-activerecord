# src/rhosocial/activerecord/base/deleted_snapshot.py
"""Frozen, full-column snapshots of rows removed by a delete."""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Any, AsyncGenerator, Dict, Generator, Mapping, Optional, Tuple

from collections.abc import Mapping as MappingABC

from ..backend.dialect.exceptions import UnsupportedFeatureError


def _freeze(value: Any) -> Any:
    """Recursively turn mutable containers into immutable equivalents."""
    if isinstance(value, MappingABC):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple, set, frozenset)):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class DeletedRecordSnapshot:
    """The full row as it existed immediately before a successful delete."""

    model_name: str
    primary_key: Mapping[str, Any]
    fields: Mapping[str, Any]
    deleted_at: datetime


class DeletedSnapshotMixin:
    """Synchronous snapshot storage and full-row pre-read behaviour."""

    @property
    def deleted_snapshot(self) -> Optional[DeletedRecordSnapshot]:
        """The last successful delete snapshot, or ``None``."""
        return getattr(self, "_deleted_snapshot", None)

    def _clear_deleted_snapshot(self) -> None:
        self._deleted_snapshot = None

    def _snapshot_identity(self) -> Tuple[Any, ...]:
        """The primary-key values that identify this instance's row."""
        return tuple(getattr(self, field, None) for field in self.__class__.primary_key_fields())

    @classmethod
    def _snapshot_identity_of(cls, row: Any) -> Tuple[Any, ...]:
        """The primary-key values of a read row, matched by field name.

        Accepts either a model-shaped row (attribute access) or the field-keyed
        mapping a RETURNING result is adapted to.
        """
        if isinstance(row, MappingABC):
            return tuple(row.get(field) for field in cls.primary_key_fields())
        return tuple(getattr(row, field, None) for field in cls.primary_key_fields())

    @classmethod
    def _snapshot_identity_key(cls, values: Tuple[Any, ...]) -> Tuple[Any, ...]:
        """A hashable form of an identity, for matching returned rows.

        A driver row may carry a list where the model holds a scalar (Oracle's
        output binds arrive as lists), and a list cannot be a dict key.
        """
        return tuple(
            tuple(item) if isinstance(item, (list, set, frozenset)) else item
            for item in values
        )

    @classmethod
    def _snapshot_field_names(cls) -> Tuple[str, ...]:
        """Model fields that map to ordinary table columns.

        Derived fields are not table columns and are excluded.
        """
        derived = getattr(cls, "__derived_fields__", {}) or {}
        rendered = []
        seen_columns = set()
        for field in cls.model_fields:
            if field in derived:
                continue
            column = cls.get_column_name(field)
            if column in seen_columns:
                continue
            seen_columns.add(column)
            rendered.append(field)
        return tuple(rendered)

    def _build_deleted_snapshot(
        self,
        row: Any,
        *,
        deleted_at: datetime,
    ) -> DeletedRecordSnapshot:
        """Create a full-column snapshot from a read row or a field-keyed mapping."""
        model_cls = self.__class__
        is_mapping = isinstance(row, MappingABC)

        def read(field: str) -> Any:
            if is_mapping:
                if field not in row:
                    raise UnsupportedFeatureError(
                        model_cls.__name__,
                        "full-row delete snapshot",
                        f"the read row does not carry field {field!r}",
                    )
                return row[field]
            if not hasattr(row, field):
                raise UnsupportedFeatureError(
                    model_cls.__name__,
                    "full-row delete snapshot",
                    f"the read row does not carry field {field!r}",
                )
            return getattr(row, field)

        fields: Dict[str, Any] = {}
        for field in model_cls._snapshot_field_names():
            fields[field] = read(field)

        primary_key: Dict[str, Any] = {}
        for field in model_cls.primary_key_fields():
            primary_key[field] = read(field)

        return DeletedRecordSnapshot(
            model_name=model_cls.__name__,
            primary_key=_freeze(primary_key),
            fields=_freeze(fields),
            deleted_at=deleted_at,
        )

    def _read_snapshot_row(self, *, lock: bool = False) -> Any:
        """Read the current full row by primary key, or ``None``.

        ``lock`` asks for a row lock (``FOR UPDATE`` or the dialect's
        equivalent) so the row cannot be replaced between the read and the
        delete.
        """
        query = self.__class__.query().where(
            self.__class__._build_pk_where_predicate(self._get_pk_value())
        )
        if lock:
            rows = query.for_update().all()
            return rows[0] if rows else None
        return query.one()

    @contextmanager
    def _snapshot_transaction(self, isolation_level: Any = None) -> Generator[None, None, None]:
        """Open one transaction when the write and pre-read need one."""
        backend = self.backend()
        if not backend.in_transaction:
            with backend.transaction(isolation_level=isolation_level):
                yield
            return
        yield


class AsyncDeletedSnapshotMixin(DeletedSnapshotMixin):
    """Asynchronous snapshot pre-read behaviour."""

    async def _read_snapshot_row(self, *, lock: bool = False) -> Any:
        query = self.__class__.query().where(
            self.__class__._build_pk_where_predicate(self._get_pk_value())
        )
        if lock:
            rows = await query.for_update().all()
            return rows[0] if rows else None
        return await query.one()

    @asynccontextmanager
    async def _snapshot_transaction(
        self, isolation_level: Any = None
    ) -> AsyncGenerator[None, None]:
        backend = self.backend()
        if not backend.in_transaction:
            async with backend.transaction(isolation_level=isolation_level):
                yield
            return
        yield


__all__ = [
    "DeletedRecordSnapshot",
    "DeletedSnapshotMixin",
    "AsyncDeletedSnapshotMixin",
]
