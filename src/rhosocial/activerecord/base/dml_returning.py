# src/rhosocial/activerecord/base/dml_returning.py
"""Build the shared insert-return request from a model class.

The dialect answers ``suggest_dml_returning``; the model side must supply the
same facts for every backend: the object kind (a view is not assumed writable),
the primary-key shape, whether a natural key exists, whether the caller already
supplied the key, and whether this is a bulk write. Version stays on the dialect
and never travels in this request.
"""

from __future__ import annotations

from typing import Any, FrozenSet

from ..backend.suggestion.definitions import (
    DMLReturningRequest,
    ObjectKind,
    PrimaryKeyShape,
    ReturningMechanism,
)

#: Mechanisms whose result arrives with the write statement itself. A
#: suggestion that names one of these may ask the backend for returning columns;
#: ``FOLLOW_UP`` and ``LAST_INSERT_ID`` may not.
IMMEDIATE_RETURNING_MECHANISMS: FrozenSet[ReturningMechanism] = frozenset(
    {
        ReturningMechanism.RETURNING,
        ReturningMechanism.OUTPUT,
        ReturningMechanism.RETURNING_INTO,
    }
)


def build_dml_returning_request(
    model_cls: Any, *, bulk: bool, caller_key: bool
) -> DMLReturningRequest:
    """Assemble the shared request from a model's own declarations.

    ``__object_kind__`` is optional and defaults to ``ObjectKind.TABLE``; a
    model that maps a view declares ``__object_kind__ = ObjectKind.VIEW`` and
    the dialect answers that the object is not writable.
    """
    pk_columns = model_cls.primary_key_columns()
    primary_key = None
    if pk_columns:
        fields = tuple(model_cls._get_field_name(col) for col in pk_columns)
        primary_key = PrimaryKeyShape(
            columns=tuple(pk_columns),
            integer=all(model_cls.field_python_type(field) is int for field in fields),
            database_generated=(
                any(field in model_cls.identity_pk_fields() for field in fields)
                or model_cls.pk_auto_generated()
            ),
        )

    object_kind = getattr(model_cls, "__object_kind__", ObjectKind.TABLE)
    if not isinstance(object_kind, ObjectKind):
        object_kind = ObjectKind(object_kind)

    return DMLReturningRequest(
        object_kind=object_kind,
        primary_key=primary_key,
        natural_key=bool(model_cls.natural_key()),
        caller_key=caller_key,
        bulk=bulk,
    )
