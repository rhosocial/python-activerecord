# src/rhosocial/activerecord/base/dml_returning.py
"""Build the shared DML-return request from a model class.

The dialect answers ``suggest_dml_returning``; the model side must supply the
same facts for every backend: the operation (INSERT/UPDATE/DELETE), the object
kind (a view is not assumed writable), the primary-key shape, whether a natural
key exists, whether the caller already supplied the key, and whether this is a
bulk write. Version stays on the dialect and never travels in this request.
"""

from __future__ import annotations

from typing import ClassVar, FrozenSet

from ..backend.suggestion.definitions import (
    DMLOperation,
    DMLReturningRequest,
    ObjectKind,
    PrimaryKeyShape,
    ReturningMechanism,
)


class DMLReturningMixin:
    """Request construction shared by sync and async ActiveRecord models."""

    #: Mechanisms whose result arrives with the write statement itself. A
    #: suggestion that names one of these may ask the backend for returning
    #: columns; ``FOLLOW_UP`` and ``LAST_INSERT_ID`` may not.
    IMMEDIATE_RETURNING_MECHANISMS: ClassVar[FrozenSet[ReturningMechanism]] = frozenset(
        {
            ReturningMechanism.RETURNING,
            ReturningMechanism.OUTPUT,
            ReturningMechanism.RETURNING_INTO,
        }
    )

    @classmethod
    def _build_dml_returning_request(
        cls,
        *,
        operation: DMLOperation = DMLOperation.INSERT,
        bulk: bool,
        caller_key: bool,
    ) -> DMLReturningRequest:
        """Assemble the shared request from the model's own declarations."""
        pk_columns = cls.primary_key_columns()
        primary_key = None
        if pk_columns:
            fields = tuple(cls._get_field_name(column) for column in pk_columns)
            primary_key = PrimaryKeyShape(
                columns=tuple(pk_columns),
                integer=all(cls.field_python_type(field) is int for field in fields),
                database_generated=(
                    any(field in cls.identity_pk_fields() for field in fields)
                    or cls.pk_auto_generated()
                ),
            )

        object_kind = getattr(cls, "__object_kind__", ObjectKind.TABLE)
        if not isinstance(object_kind, ObjectKind):
            object_kind = ObjectKind(object_kind)

        return DMLReturningRequest(
            object_kind=object_kind,
            primary_key=primary_key,
            natural_key=bool(cls.natural_key()),
            caller_key=caller_key,
            bulk=bulk,
            operation=operation,
        )

    def _caller_key_is_known(self) -> bool:
        """Whether this instance already holds every primary-key value.

        INSERT reads this from the prepared payload; UPDATE and DELETE read it
        from the instance, whose current key is the one the write addresses.
        """
        fields = tuple(
            self.__class__._get_field_name(column)
            for column in self.__class__.primary_key_columns()
        )
        return bool(fields) and all(getattr(self, field, None) is not None for field in fields)


__all__ = ["DMLReturningMixin"]
