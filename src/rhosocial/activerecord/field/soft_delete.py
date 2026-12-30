# src/rhosocial/activerecord/field/soft_delete.py
"""Module providing soft delete functionality.

Two classes, per "who defines the column, who declares it":

* :class:`SoftDeleteMixin` — **semantics only** (mark / filter / restore).
  Declares no field; point it at the model's declared datetime field via
  ``__deleted_at_field__``.
* :class:`DefaultSoftDeleteMixin` — adds the conventional
  ``deleted_at: Optional[datetime]`` field.
* :class:`AsyncSoftDeleteMixin` / :class:`DefaultAsyncSoftDeleteMixin` —
  async ``restore`` counterparts of the above.

For async models use the ``Async*`` variants, which keep sync/async on
equal footing without mixing execution models.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

from pydantic import Field

from ..backend.expression import ComparisonPredicate, IsNullPredicate, Parameter
from ..backend.expression.column_types import Column
from ..interface.base import ModelEvent
from ..interface.update import IDeleteBehavior
from ..query import ActiveQuery
from ..types import WriteOperation
from .field_config import FieldConfigValidationHandler


class SoftDeleteMixin(IDeleteBehavior):
    """Soft-delete *semantics* — declares no field.

    The model (or a subclass like :class:`DefaultSoftDeleteMixin`) declares
    a datetime field and points at it by overriding
    :meth:`deleted_at_field`; it must exist or the class is rejected at
    definition time.
    """

    _feature_handlers = [FieldConfigValidationHandler]

    def __init__(self, **data):
        """Register the update-family handler for the deletion marker."""
        super().__init__(**data)
        self.on(ModelEvent.BEFORE_UPDATE, self._stamp_deleted_at_on_update)

    def _stamp_deleted_at_on_update(
        self, instance, *, data=None, now=None, operation=None, **kwargs
    ) -> None:
        """Set or clear ``deleted_at`` from the event's single clock.

        Soft delete and restore are update sub-operations: they share the
        ``now`` carried by BEFORE_UPDATE with every timestamp field.
        """
        field_name = self.deleted_at_field()
        if operation is WriteOperation.SOFT_DELETE:
            stamp = now if now is not None else datetime.now(timezone.utc)
            setattr(instance, field_name, stamp)
            if data is not None:
                data[field_name] = stamp
        elif operation is WriteOperation.RESTORE:
            setattr(instance, field_name, None)
            if data is not None:
                data[field_name] = None

    @classmethod
    def no_track_fields_from_mixins(cls) -> Set[str]:
        """The soft-delete marker is framework-managed, never user-changed."""
        return super().no_track_fields_from_mixins() | {cls.deleted_at_field()}

    @classmethod
    def deleted_at_field(cls) -> str:
        """The soft-delete field -- declared by overriding this method.

        The default is the conventional ``deleted_at`` column. A model
        whose soft-delete column has another name overrides the method; the
        field-config validator then checks that overriding answer, so a
        renamed column that does not exist fails at class definition.
        """
        return "deleted_at"

    @classmethod
    def _validate_model_config(cls) -> None:
        """Fail fast when the configured field name does not exist.

        Invoked by :class:`FieldConfigValidationHandler` from the metaclass,
        so it runs once at class definition — see that module for why this
        cannot live in ``__init__``.
        """
        field_name = cls.deleted_at_field()
        if field_name not in cls.model_fields:
            raise TypeError(
                f"{cls.__name__}: deleted_at_field() = {field_name!r} does "
                f"not name a model field. Declare the soft-delete field (e.g. "
                f"`{field_name}: Optional[datetime] = Field(default=None)`) or "
                f"use DefaultSoftDeleteMixin."
            )

    @classmethod
    def _deleted_at_column(cls) -> str:
        """The database column name for the soft-delete field (UseColumn-aware)."""
        return cls.get_column_name(cls.deleted_at_field())

    def _mark_as_deleted(self, instance: "SoftDeleteMixin", **kwargs):
        """Mark record as soft deleted by setting the configured field."""
        setattr(instance, self.deleted_at_field(), datetime.now(timezone.utc))

    def prepare_delete(self) -> Dict[str, Any]:
        """Prepare soft-delete data through the BEFORE_UPDATE event.

        Soft delete is an update sub-operation; the event carries one clock so
        ``deleted_at`` and ``updated_at`` cannot drift apart.
        """
        data: Dict[str, Any] = {}
        self._trigger_event(
            ModelEvent.BEFORE_UPDATE, data=data, operation=WriteOperation.SOFT_DELETE
        )
        return data

    @classmethod
    def query(cls) -> "ActiveQuery":
        """Return query creator excluding soft-deleted records."""
        backend = cls.backend()
        # An explicit node rather than the column's operator: the reference is
        # bare (no annotation consulted), and a bare Column offers no
        # operations by design.
        non_deleted_condition = IsNullPredicate(
            backend.dialect, Column(backend.dialect, cls._deleted_at_column())
        )
        return super().query().where(non_deleted_condition)

    @classmethod
    def query_with_deleted(cls) -> "ActiveQuery":
        """Return query including all records (no soft delete filter)."""
        return super().query()

    @classmethod
    def query_only_deleted(cls) -> "ActiveQuery":
        """Return query for only soft-deleted records."""
        backend = cls.backend()
        deleted_condition = IsNullPredicate(
            backend.dialect, Column(backend.dialect, cls._deleted_at_column()), is_not=True
        )
        return super().query().where(deleted_condition)

    def _build_restore_condition(self):
        """Create the WHERE predicate identifying the record to restore.

        Pure computation shared by sync ``restore`` and async
        :meth:`AsyncSoftDeleteMixin.restore`; no I/O is performed here so the
        two execution models never mix.
        """
        backend = self.backend()
        dialect = backend.dialect

        if self.is_composite_pk():
            pk_cols = self.primary_key_columns()
            condition_expr = None
            for col in pk_cols:
                pk_value = getattr(self, self._get_field_name(col))
                if pk_value is not None:
                    col_expr = Column(dialect, col)
                    pred = ComparisonPredicate(dialect, "=", col_expr, Parameter(dialect, pk_value))
                    condition_expr = pred if condition_expr is None else condition_expr & pred
        else:
            pk_column = Column(dialect, self.primary_key())
            pk_value = getattr(self, self.primary_key())
            condition_expr = ComparisonPredicate(
                dialect, "=", pk_column, Parameter(dialect, pk_value)
            )

        return condition_expr

    def restore(self) -> int:
        """Restore a soft-deleted record using expression system."""
        field_name = self.deleted_at_field()
        if getattr(self, field_name) is None:
            return 0

        from ..backend.options import UpdateOptions

        restore_data: Dict[str, Any] = {}
        self._trigger_event(
            ModelEvent.BEFORE_UPDATE, data=restore_data, operation=WriteOperation.RESTORE
        )
        data = {
            self.__class__.get_column_name(field): value for field, value in restore_data.items()
        }
        condition_expr = self._build_restore_condition()
        update_options = UpdateOptions(
            table=self.table_name(),
            schema_name=self.effective_schema_name(),
            data=data,
            where=condition_expr,
        )

        result = self.backend().update(update_options)

        if result.affected_rows > 0:
            setattr(self, field_name, None)
            self.reset_tracking()

        return result.affected_rows


class AsyncSoftDeleteMixin(SoftDeleteMixin):
    """Async counterpart of :class:`SoftDeleteMixin`.

    Overrides :meth:`prepare_delete` and :meth:`restore` to await the event
    dispatch and backend I/O; all semantics are inherited.
    """

    async def prepare_delete(self) -> Dict[str, Any]:
        """Async soft-delete data through the same BEFORE_UPDATE event."""
        data: Dict[str, Any] = {}
        await self._trigger_event(
            ModelEvent.BEFORE_UPDATE, data=data, operation=WriteOperation.SOFT_DELETE
        )
        return data

    async def restore(self) -> int:
        """Restore a soft-deleted record asynchronously using expression system."""
        field_name = self.deleted_at_field()
        if getattr(self, field_name) is None:
            return 0

        from ..backend.options import UpdateOptions

        restore_data: Dict[str, Any] = {}
        await self._trigger_event(
            ModelEvent.BEFORE_UPDATE, data=restore_data, operation=WriteOperation.RESTORE
        )
        data = {
            self.__class__.get_column_name(field): value for field, value in restore_data.items()
        }
        condition_expr = self._build_restore_condition()
        update_options = UpdateOptions(
            table=self.table_name(),
            schema_name=self.effective_schema_name(),
            data=data,
            where=condition_expr,
        )

        result = await self.backend().update(update_options)

        if result.affected_rows > 0:
            setattr(self, field_name, None)
            self.reset_tracking()

        return result.affected_rows


class DefaultSoftDeleteMixin(SoftDeleteMixin):
    """Soft-delete semantics with the conventional field declared.

    Adds ``deleted_at: Optional[datetime]`` (default ``None``) so models can
    simply mix it in.  Use :class:`SoftDeleteMixin` directly when the field
    should carry a different Python name or column.
    """

    deleted_at: Optional[datetime] = Field(default=None)


class DefaultAsyncSoftDeleteMixin(AsyncSoftDeleteMixin):
    """Async soft-delete semantics with the conventional field declared."""

    deleted_at: Optional[datetime] = Field(default=None)
