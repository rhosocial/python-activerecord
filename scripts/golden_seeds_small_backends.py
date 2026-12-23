# scripts/golden_seeds_small_backends.py
"""Manual constructor seeds for the ten backend kinds the automatic search could not build.

SNOWFLAKE (4), FIREBIRD (4) and BIGQUERY (2) are the remaining gaps in
``.claude/plan/2026-11-29/full-coverage-gaps.md``. The generic factory in
``golden_vector_full`` and the bounded search in ``golden_vector_seeds_auto``
both fail on these constructors: their annotations are forward references,
their validators demand specific enums / value objects, or both. The seeds
below construct each node directly, with explicit imports only.

Each seed is a zero-argument callable. ``validate()`` applies the same byte
contract as the golden-vector generator::

    serialize -> json.dumps(separators=(",", ":"), ensure_ascii=False)
              -> json.loads -> deserialize(core + own, frozen) -> serialize
              -> json.dumps -> byte-identical

No vector directory or core code is touched by this module.
"""

import importlib
import json

from rhosocial.activerecord.backend.expression.objects.relation import MaterializedView
from rhosocial.activerecord.backend.expression.objects.type_ import Domain
from rhosocial.activerecord.backend.expression.types.integer import IntegerType
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)
from rhosocial.activerecord.backend.impl.bigquery.expression.objects.table import (
    BigQueryPartitionDecoratedTable,
)
from rhosocial.activerecord.backend.impl.bigquery.expression.statements.materialized_view import (
    BigQueryAlterMaterializedViewSetOptionsStatement,
)
from rhosocial.activerecord.backend.impl.firebird.expression.column_types.column import (
    FirebirdColumnDefinition,
)
from rhosocial.activerecord.backend.impl.firebird.expression.statements.blob import (
    FirebirdBlobLiteralExpression,
)
from rhosocial.activerecord.backend.impl.firebird.expression.statements.ddl.domain import (
    FirebirdAlterDomainExpression,
    FirebirdCreateDomainExpression,
    FirebirdDomainAlterMode,
)
from rhosocial.activerecord.backend.impl.snowflake.expression.introspection.introspection import (
    SnowflakeObjectExistsQueryStatement,
)
from rhosocial.activerecord.backend.impl.snowflake.expression.statements.ddl.type import (
    SnowflakeObjectTypeDefinition,
    SnowflakeScalarTypeDefinition,
    SnowflakeTypeField,
)
from rhosocial.activerecord.backend.introspection.types import ItemKind


def _snowflake_object_exists_query_statement():
    return SnowflakeObjectExistsQueryStatement(None, ItemKind.SEQUENCE, "x")


def _snowflake_object_type_definition():
    return SnowflakeObjectTypeDefinition(None, [SnowflakeTypeField(None, "x", IntegerType(None))])


def _snowflake_scalar_type_definition():
    return SnowflakeScalarTypeDefinition(None, IntegerType(None))


def _snowflake_type_field():
    return SnowflakeTypeField(None, "x", IntegerType(None))


def _firebird_alter_domain_expression():
    return FirebirdAlterDomainExpression(
        None, Domain(None, "d"), mode=FirebirdDomainAlterMode.DROP_DEFAULT
    )


def _firebird_blob_literal_expression():
    return FirebirdBlobLiteralExpression(None, Parameter(None, "x", inline=True))


def _firebird_column_definition():
    return FirebirdColumnDefinition(None, "x", IntegerType(None))


def _firebird_create_domain_expression():
    return FirebirdCreateDomainExpression(None, Domain(None, "d"), IntegerType(None))


def _bigquery_alter_materialized_view_set_options_statement():
    return BigQueryAlterMaterializedViewSetOptionsStatement(
        None, MaterializedView(None, "mv"), {"enable_refresh": True}
    )


def _bigquery_partition_decorated_table():
    return BigQueryPartitionDecoratedTable(None, "t", "20260101")


#: Kinds that construct but cannot survive the shipped byte round-trip.
#: ``SnowflakeObjectExistsQueryStatement.__init__`` stores its ``kind`` word in
#: ``self.kind``, shadowing the ``BaseExpression.kind()`` classmethod that
#: ``serialize`` calls. Any instance -- including one rebuilt from an artifact
#: by the registry's own class -- therefore raises
#: ``TypeError: 'str' object is not callable`` on write. Fixing it needs a
#: backend source change (store the word under a different attribute and teach
#: ``get_params`` / the formatter to read it), which is out of scope here.
UNSOLVED = {
    "snowflake_object_exists_query_statement": (
        "class stores self.kind as a str, shadowing BaseExpression.kind(); "
        "serialize() raises TypeError: 'str' object is not callable"
    ),
}

#: kind -> zero-argument constructor callable
SEEDS = {
    "snowflake_object_exists_query_statement": _snowflake_object_exists_query_statement,
    "snowflake_object_type_definition": _snowflake_object_type_definition,
    "snowflake_scalar_type_definition": _snowflake_scalar_type_definition,
    "snowflake_type_field": _snowflake_type_field,
    "firebird_alter_domain_expression": _firebird_alter_domain_expression,
    "firebird_blob_literal_expression": _firebird_blob_literal_expression,
    "firebird_column_definition": _firebird_column_definition,
    "firebird_create_domain_expression": _firebird_create_domain_expression,
    "bigquery_alter_materialized_view_set_options_statement": (
        _bigquery_alter_materialized_view_set_options_statement
    ),
    "bigquery_partition_decorated_table": _bigquery_partition_decorated_table,
}


BACKENDS = ("snowflake", "firebird", "bigquery")


def _registry(backend):
    module = importlib.import_module(
        f"rhosocial.activerecord.backend.impl.{backend}.expression_registry"
    )
    own = vars(module).get(f"{backend.upper()}_EXPRESSIONS") or {}
    return ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, own)).freeze(), own


def _encode(node):
    return json.dumps(serialize(node), separators=(",", ":"), ensure_ascii=False)


def validate():
    """Check the byte contract for every seed not listed in :data:`UNSOLVED`.

    Returns ``(ok, failures, validated)``. ``ok`` is true only when every seed that can be
    written survived ``serialize -> json -> deserialize -> serialize`` byte for
    byte. Kinds in :data:`UNSOLVED` are reported there, not counted as failures,
    because the defect is upstream of the seed.
    """
    failures = []
    validated = []
    for backend in BACKENDS:
        registry, own = _registry(backend)
        for kind, factory in SEEDS.items():
            if kind not in own or kind in UNSOLVED:
                continue
            try:
                node = factory()
                text = _encode(node)
                rebuilt = deserialize(json.loads(text), registry=registry)
                again = _encode(rebuilt)
                if text != again:
                    failures.append((kind, f"bytes differ:\n  first: {text}\n  again: {again}"))
                    continue
                module_name, _, class_name = own[kind].rpartition(".")
                cls = getattr(importlib.import_module(module_name), class_name)
                if type(node) is not cls:
                    failures.append((kind, f"seed built {type(node)}, mapping names {cls}"))
                else:
                    validated.append(kind)
            except Exception as exc:  # noqa: BLE001 - report every seed's refusal
                failures.append((kind, f"{type(exc).__name__}: {exc}"))
    return not failures, failures, validated


if __name__ == "__main__":
    ok, failures, validated = validate()
    print(f"validated: {len(validated)}; unsolved: {len(UNSOLVED)}; failures: {len(failures)}")
    for kind, reason in failures:
        print(f"  FAIL {kind}: {reason}")
    for kind, reason in UNSOLVED.items():
        print(f"  UNSOLVED {kind}: {reason}")
    for backend in BACKENDS:
        _, own = _registry(backend)
        for kind in sorted(validated):
            if kind in own:
                print(f"{kind}: {_encode(SEEDS[kind]())}")
    raise SystemExit(0 if ok else 1)
