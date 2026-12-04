# src/rhosocial/activerecord/base/dml_follow_up.py
"""Object-oriented follow-up read behaviour for ActiveRecord models.

The suggestion layer returns a recipe (``FollowUpReadPlan``), not SQL. A model
turns that recipe into a SELECT built with its own query builder, so every
backend follows the same execution path and none of them has to guess which
columns or key identify the row.
"""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from typing import Any, AsyncGenerator, Generator, Optional

from ..backend.errors import RecordNotFound
from ..backend.expression import Column, ComparisonPredicate, LogicalPredicate, Parameter
from ..backend.suggestion.definitions import (
    FollowUpKeySource,
    FollowUpLock,
    FollowUpReadPlan,
    ReturningConsistency,
)


class DMLFollowUpMixin:
    """Synchronous follow-up read behaviour shared by every model."""

    def _follow_up_predicate(
        self,
        plan: FollowUpReadPlan,
        write_predicate: Any = None,
    ) -> Any:
        """Build the WHERE predicate that identifies the row to read back."""
        if plan.key_source is FollowUpKeySource.WRITE_PREDICATE:
            if write_predicate is None:
                raise ValueError("a follow-up read by WRITE_PREDICATE needs the write predicate")
            return write_predicate

        if plan.key_source is FollowUpKeySource.PRIMARY_KEY:
            return self.__class__._build_pk_where_predicate(self._get_pk_value())

        dialect = self.backend().dialect
        fields = self.__class__.natural_key()
        columns = tuple(self.__class__.column_name(field) for field in fields)
        if not columns:
            raise ValueError("a follow-up read by NATURAL_KEY needs a declared natural key")
        predicates = []
        for field, column_name in zip(fields, columns):
            value = getattr(self, field, None)
            if value is None:
                raise ValueError(
                    f"natural-key field {field!r} has no value; " "cannot identify the row"
                )
            predicates.append(
                ComparisonPredicate(
                    dialect, "=", Column(dialect, column_name), Parameter(dialect, value)
                )
            )
        if len(predicates) == 1:
            return predicates[0]
        return LogicalPredicate(dialect, "AND", *predicates)

    def _copy_follow_up_row(self, row: Any) -> None:
        """Copy a read row's model fields onto this live instance."""
        for field in self.__class__.model_fields:
            if hasattr(row, field):
                setattr(self, field, getattr(row, field))

    def _copy_follow_up_mapping(self, row: Any) -> None:
        """Copy a field-keyed mapping, such as an adapted RETURNING row."""
        for field, value in row.items():
            if field in self.__class__.model_fields:
                setattr(self, field, value)

    def _read_follow_up(
        self,
        plan: FollowUpReadPlan,
        *,
        write_predicate: Any = None,
    ) -> Any:
        """Read the row identified by *plan* and copy its fields onto self."""
        predicate = self._follow_up_predicate(plan, write_predicate)
        query = self.__class__.query().where(predicate)
        if plan.lock is FollowUpLock.ROW:
            # Oracle (before 23ai) rejects FOR UPDATE combined with row
            # limiting, and a keyed read matches at most one row anyway.
            rows = query.for_update().all()
            row = rows[0] if rows else None
        else:
            row = query.one()
        if row is None:
            raise RecordNotFound(f"follow-up read found no row for {self.__class__.__name__}")
        self._copy_follow_up_row(row)
        return row

    @contextmanager
    def _follow_up_transaction(
        self, plan: Optional[FollowUpReadPlan]
    ) -> Generator[None, None, None]:
        """Open one transaction when the plan requires it and none is active."""
        backend = self.backend()
        if (
            plan is not None
            and plan.consistency is ReturningConsistency.SAME_TRANSACTION
            and not backend.in_transaction
        ):
            with backend.transaction():
                yield
            return
        yield


class AsyncDMLFollowUpMixin(DMLFollowUpMixin):
    """Asynchronous follow-up read behaviour shared by every async model."""

    async def _read_follow_up(
        self,
        plan: FollowUpReadPlan,
        *,
        write_predicate: Any = None,
    ) -> Any:
        """Read the row identified by *plan* and copy its fields onto self."""
        predicate = self._follow_up_predicate(plan, write_predicate)
        query = self.__class__.query().where(predicate)
        if plan.lock is FollowUpLock.ROW:
            # See the synchronous counterpart: no row limit with a lock.
            rows = await query.for_update().all()
            row = rows[0] if rows else None
        else:
            row = await query.one()
        if row is None:
            raise RecordNotFound(f"follow-up read found no row for {self.__class__.__name__}")
        self._copy_follow_up_row(row)
        return row

    @asynccontextmanager
    async def _follow_up_transaction(
        self, plan: Optional[FollowUpReadPlan]
    ) -> AsyncGenerator[None, None]:
        """Async counterpart of :meth:`DMLFollowUpMixin._follow_up_transaction`."""
        backend = self.backend()
        if (
            plan is not None
            and plan.consistency is ReturningConsistency.SAME_TRANSACTION
            and not backend.in_transaction
        ):
            async with backend.transaction():
                yield
            return
        yield


__all__ = ["DMLFollowUpMixin", "AsyncDMLFollowUpMixin"]
