# scripts/golden_seeds_mysql_postgres.py
"""Manual constructor seeds for the MYSQL/POSTGRES kinds generic search could not build.

The generic factory in ``golden_vector_full`` and the candidate search in
``golden_vector_seeds_auto`` both construct nodes with ``dialect=None`` and
placeholder scalars. The kinds below instead need a concrete dialect and real
nested nodes (a ``Table``, a ``DataType``, an alter action, a partition
definition, ...). The seeds here are deliberately semantically dull: the only
contract is that they construct, serialize with the shipped codec, survive a
JSON round trip through the backend's own registry, and re-serialize to the
same bytes.

``SEEDS`` maps wire kind -> zero-arg callable returning a fresh node. Every
callable is explicit; nothing is discovered by introspection at seed time.
``validate()`` runs the exact byte check used by the golden-vector pipeline.
"""

import json

from rhosocial.activerecord.backend.expression.objects import MaterializedView, Table
from rhosocial.activerecord.backend.expression.statements.ddl_domain import DropDomainDefaultAction
from rhosocial.activerecord.backend.expression.statements.ddl_partition import (
    PartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.expression.types.integer import IntegerType
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.column_types.column import (
    MySQLColumnDefinition,
)
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLAnalyzePartitionExpression,
    MySQLCheckPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLOptimizePartitionExpression,
    MySQLPartitionTableExpression,
    MySQLRebuildPartitionExpression,
    MySQLRemovePartitioningExpression,
    MySQLReorganizePartitionExpression,
    MySQLRepairPartitionExpression,
    MySQLTruncatePartitionExpression,
)
from rhosocial.activerecord.backend.impl.mysql.expression_registry import MYSQL_EXPRESSIONS
from rhosocial.activerecord.backend.impl.postgres.dialect import PostgresDialect
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.column import (
    PostgresColumnDefinition,
)
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.comment import (
    PostgresCommentOnStatement,
)
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.domain import (
    PostgresAlterDomainExpression,
    PostgresCreateDomainExpression,
)
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.extension_index import (
    PostgresLtreeIndexExpression,
    PostgresSpatialIndexExpression,
    PostgresTrgmIndexExpression,
)
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.mv import (
    PostgresAlterMaterializedViewStatement,
    PostgresRenameMaterializedViewAction,
)
from rhosocial.activerecord.backend.impl.postgres.expression.statements.ddl.type import (
    PostgresAddTypeAttributeAction,
    PostgresAlterTypeAttributeAction,
    PostgresBaseTypeDefinition,
    PostgresCreateRangeTypeExpression,
    PostgresRangeTypeDefinition,
    PostgresSetTypePropertiesAction,
)
from rhosocial.activerecord.backend.impl.postgres.expression.types.types import PostgresArrayType
from rhosocial.activerecord.backend.impl.postgres.expression_registry import POSTGRES_EXPRESSIONS

_MYSQL = MySQLDialect()
_POSTGRES = PostgresDialect()


# --- MYSQL ---------------------------------------------------------------
def _mysql_table():
    return Table(_MYSQL, "t")


def _mysql_add_partition():
    return MySQLAddPartitionExpression(
        _MYSQL,
        _mysql_table(),
        [PartitionDefinitionExpression(_MYSQL, "p0")],
    )


def _mysql_analyze_partition():
    return MySQLAnalyzePartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_check_partition():
    return MySQLCheckPartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_coalesce_partition():
    return MySQLCoalescePartitionExpression(_MYSQL, _mysql_table(), 1)


def _mysql_column_definition():
    return MySQLColumnDefinition(_MYSQL, "c", IntegerType())


def _mysql_drop_partition():
    return MySQLDropPartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_exchange_partition():
    return MySQLExchangePartitionExpression(_MYSQL, _mysql_table(), "p0", Table(_MYSQL, "e"))


def _mysql_optimize_partition():
    return MySQLOptimizePartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_partition_table():
    return MySQLPartitionTableExpression(_MYSQL, _mysql_table())


def _mysql_rebuild_partition():
    return MySQLRebuildPartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_remove_partitioning():
    return MySQLRemovePartitioningExpression(_MYSQL, _mysql_table())


def _mysql_reorganize_partition():
    return MySQLReorganizePartitionExpression(
        _MYSQL,
        _mysql_table(),
        "p0",
        [PartitionDefinitionExpression(_MYSQL, "p1")],
    )


def _mysql_repair_partition():
    return MySQLRepairPartitionExpression(_MYSQL, _mysql_table(), ["p0"])


def _mysql_truncate_partition():
    return MySQLTruncatePartitionExpression(_MYSQL, _mysql_table(), ["p0"])


# --- POSTGRES ------------------------------------------------------------
def _postgres_type_attribute(package):
    return package(_POSTGRES, "attr", IntegerType())


def _postgres_add_type_attribute():
    return _postgres_type_attribute(PostgresAddTypeAttributeAction)


def _postgres_alter_type_attribute():
    return _postgres_type_attribute(PostgresAlterTypeAttributeAction)


def _postgres_alter_domain():
    return PostgresAlterDomainExpression(
        _POSTGRES,
        "d",
        DropDomainDefaultAction(_POSTGRES),
    )


def _postgres_alter_materialized_view():
    return PostgresAlterMaterializedViewStatement(
        _POSTGRES,
        MaterializedView(_POSTGRES, "mv"),
        PostgresRenameMaterializedViewAction(_POSTGRES, "mv2"),
    )


def _postgres_array_type():
    return PostgresArrayType(_POSTGRES, element_type=IntegerType())


def _postgres_base_type_definition():
    return PostgresBaseTypeDefinition(
        _POSTGRES,
        input_function="pg_catalog.in",
        output_function="pg_catalog.out",
    )


def _postgres_column_definition():
    return PostgresColumnDefinition(_POSTGRES, "c", IntegerType())


def _postgres_comment_on():
    return PostgresCommentOnStatement(_POSTGRES, "TABLE", Table(_POSTGRES, "t"), comment="c")


def _postgres_create_domain():
    return PostgresCreateDomainExpression(_POSTGRES, "d", IntegerType())


def _postgres_create_range_type():
    return PostgresCreateRangeTypeExpression(_POSTGRES, "r", IntegerType())


def _postgres_index(package):
    return package(_POSTGRES, "idx", Table(_POSTGRES, "t"), ["c"])


def _postgres_ltree_index():
    return _postgres_index(PostgresLtreeIndexExpression)


def _postgres_spatial_index():
    return _postgres_index(PostgresSpatialIndexExpression)


def _postgres_trgm_index():
    return _postgres_index(PostgresTrgmIndexExpression)


def _postgres_range_type_definition():
    return PostgresRangeTypeDefinition(_POSTGRES, IntegerType())


def _postgres_set_type_properties():
    return PostgresSetTypePropertiesAction(_POSTGRES, {"STORAGE": "plain"})


#: kind -> zero-arg callable returning a constructible, byte-round-trippable node.
SEEDS = {
    "mysql_add_partition_expression": _mysql_add_partition,
    "mysql_analyze_partition_expression": _mysql_analyze_partition,
    "mysql_check_partition_expression": _mysql_check_partition,
    "mysql_coalesce_partition_expression": _mysql_coalesce_partition,
    "mysql_column_definition": _mysql_column_definition,
    "mysql_drop_partition_expression": _mysql_drop_partition,
    "mysql_exchange_partition_expression": _mysql_exchange_partition,
    "mysql_optimize_partition_expression": _mysql_optimize_partition,
    "mysql_partition_table_expression": _mysql_partition_table,
    "mysql_rebuild_partition_expression": _mysql_rebuild_partition,
    "mysql_remove_partitioning_expression": _mysql_remove_partitioning,
    "mysql_reorganize_partition_expression": _mysql_reorganize_partition,
    "mysql_repair_partition_expression": _mysql_repair_partition,
    "mysql_truncate_partition_expression": _mysql_truncate_partition,
    "postgres_add_type_attribute_action": _postgres_add_type_attribute,
    "postgres_alter_domain_expression": _postgres_alter_domain,
    "postgres_alter_materialized_view_statement": _postgres_alter_materialized_view,
    "postgres_alter_type_attribute_action": _postgres_alter_type_attribute,
    "postgres_array_type": _postgres_array_type,
    "postgres_base_type_definition": _postgres_base_type_definition,
    "postgres_column_definition": _postgres_column_definition,
    "postgres_comment_on_statement": _postgres_comment_on,
    "postgres_create_domain_expression": _postgres_create_domain,
    "postgres_create_range_type_expression": _postgres_create_range_type,
    "postgres_ltree_index_expression": _postgres_ltree_index,
    "postgres_range_type_definition": _postgres_range_type_definition,
    "postgres_set_type_properties_action": _postgres_set_type_properties,
    "postgres_spatial_index_expression": _postgres_spatial_index,
    "postgres_trgm_index_expression": _postgres_trgm_index,
}

#: Kinds with no byte-round-trippable seed under the shipped codec.
UNSOLVED = {
    "mysql_routine_info_query_statement": (
        "MySQLRoutineInfoQueryStatement.__init__ stores its `kind` parameter on "
        "self.kind, shadowing BaseExpression.kind() (a classmethod). serialize() "
        "therefore raises TypeError: 'NoneType' object is not callable with the "
        "default None. A non-None scalar is stored verbatim and crosses JSON as a "
        "plain str/list/dict/number, none of which is callable, so the rebuilt "
        "node fails identically on the second serialize. A callable str subclass "
        "fixes the first serialize but json.dumps writes its value as a plain "
        "string, which the second serialize cannot call; deleting self.kind "
        "exposes the bound classmethod, which json.dumps refuses. No seed can "
        "round-trip without a change to the class itself."
    ),
}

REGISTRIES = {
    "mysql": ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, MYSQL_EXPRESSIONS)).freeze(),
    "postgres": ExpressionRegistry(
        merge_expressions(CORE_EXPRESSIONS, POSTGRES_EXPRESSIONS)
    ).freeze(),
}


def _encode(artifact):
    return json.dumps(artifact, separators=(",", ":"), ensure_ascii=False)


def validate():
    """Return ``(passed, failures)`` for every seed in ``SEEDS``.

    A failure is ``(kind, stage, message)``; the check is the pipeline's exact
    ``serialize -> json -> deserialize -> serialize`` byte comparison.
    """
    passed, failures = [], []
    for kind, factory in sorted(SEEDS.items()):
        registry = REGISTRIES[kind.split("_", 1)[0]]
        try:
            first = _encode(serialize(factory()))
            json.loads(first)
            rebuilt = deserialize(json.loads(first), registry=registry)
            second = _encode(serialize(rebuilt))
        except Exception as exc:  # noqa: BLE001 - report every failure, never stop early
            failures.append((kind, "roundtrip", f"{type(exc).__name__}: {exc}"))
            continue
        if first != second:
            failures.append((kind, "bytes", f"{first!r} != {second!r}"))
        else:
            passed.append(kind)
    return passed, failures


def main():
    passed, failures = validate()
    for kind, stage, message in failures:
        print(f"FAIL {kind} ({stage}): {message}")
    for kind in UNSOLVED:
        print(f"UNSOLVED {kind}: {UNSOLVED[kind]}")
    print(
        f"SEEDS: {len(SEEDS)}; passed {len(passed)}; failed {len(failures)}; "
        f"unsolved {len(UNSOLVED)}"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
