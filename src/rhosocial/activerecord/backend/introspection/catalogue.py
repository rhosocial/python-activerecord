# src/rhosocial/activerecord/backend/introspection/catalogue.py
"""The introspection scope catalogue, derived from capability switches.

A dialect already answers one ``supports_*`` switch per scope it can introspect
(:meth:`~...dialect.mixins.introspection.StructureIntrospectionMixin.
supports_table_introspection` and its siblings). Listing the scopes again in a
second hand-maintained value would be that answer written twice, and would drift
from it the first time a version gate moves. This module therefore derives the
catalogue from the switches: one mapping from scope to probe name, and a pure
function that reads it.

The probe names are the convention every backend already uses for the same
concept. A dialect that has no probe for a scope reports that scope as
unavailable -- which is the truthful answer, because no switch promised it.
"""

from typing import Dict, Tuple, TYPE_CHECKING

from .types import IntrospectionScope

if TYPE_CHECKING:  # pragma: no cover
    from ..dialect.base import SQLDialectBase

#: One capability probe per scope the catalogue can report.
SCOPE_PROBE: Dict[IntrospectionScope, str] = {
    IntrospectionScope.DATABASE: "supports_database_info",
    IntrospectionScope.SCHEMA: "supports_schema_introspection",
    IntrospectionScope.TABLE: "supports_table_introspection",
    IntrospectionScope.COLUMN: "supports_column_introspection",
    IntrospectionScope.INDEX: "supports_index_introspection",
    IntrospectionScope.FOREIGN_KEY: "supports_foreign_key_introspection",
    IntrospectionScope.VIEW: "supports_view_introspection",
    IntrospectionScope.TRIGGER: "supports_trigger_introspection",
    IntrospectionScope.SEQUENCE: "supports_sequence_introspection",
    IntrospectionScope.PARTITION: "supports_partition_metadata_introspection",
}


def introspection_scopes(dialect: "SQLDialectBase") -> Tuple[IntrospectionScope, ...]:
    """Every scope *dialect*'s capability switches declare, in enum order.

    Pure: it reads the switches and returns a tuple; it performs no I/O and
    decides nothing the switches did not already answer.
    """
    return tuple(
        scope
        for scope, probe in SCOPE_PROBE.items()
        if bool(getattr(dialect, probe, lambda: False)())
    )


__all__ = ["SCOPE_PROBE", "introspection_scopes"]
