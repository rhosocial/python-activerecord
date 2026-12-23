# scripts/golden_seeds_oracle_clickhouse.py
"""Manual constructor seeds for the Oracle and ClickHouse golden-vector gaps.

The generic candidate search in ``golden_vector_seeds_auto`` cannot build these
kinds: their constructors require real nested objects (schema objects, routine
objects, data types, refresh schedules, storage-option kinds) that a string
guess cannot fake. Every seed below is a zero-argument callable returning a
freshly built node. Content is deliberately meaningless; each node only has to
be constructible and byte-round-trippable through
``serialize -> json.dumps -> deserialize -> serialize``.

Classes are resolved from the backend's published ``*_EXPRESSIONS`` mapping,
not from hard-coded import paths. Running this module validates every seed with
the same core+own frozen registry ``golden_vector_full`` uses.

Three kinds from the gap list are NOT in ``SEEDS``. Each declares a constructor
parameter literally named ``kind``, which shadows the ``kind()`` classmethod
that ``serialize`` calls. Construction succeeds, but the first ``serialize``
raises ``TypeError: '<value>' object is not callable``; making the attribute
callable changes the wire kind away from the registered class kind, so the
artifact cannot be read back. Fixing them requires a CORE change (rename the
parameter, or have the codec call ``type(expr).kind()``), which is out of scope.
"""

import importlib
import json
from typing import Any, Callable, Dict

from golden_vector_support import encode

from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.objects.relation import MaterializedView, Table
from rhosocial.activerecord.backend.expression.objects.routine import (
    Function,
    Procedure,
    RoutineObject,
)
from rhosocial.activerecord.backend.expression.objects.sequence import Sequence
from rhosocial.activerecord.backend.expression.objects.synonym import Synonym
from rhosocial.activerecord.backend.expression.objects.trigger import Trigger
from rhosocial.activerecord.backend.expression.objects.type_ import Type
from rhosocial.activerecord.backend.expression.statements.ddl_partition import (
    PartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.expression.statements.dql import QueryStatement
from rhosocial.activerecord.backend.expression.types.integer import IntegerType
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)
from rhosocial.activerecord.backend.impl.clickhouse.expression.query_parts.storage_option import (
    ClickHouseStorageOptionKind,
)
from rhosocial.activerecord.backend.impl.clickhouse.expression.statements.materialized_view import (
    ClickHouseRefreshSchedule,
)
from rhosocial.activerecord.backend.impl.clickhouse.expression_registry import (
    CLICKHOUSE_EXPRESSIONS,
)
from rhosocial.activerecord.backend.impl.oracle.expression.objects.objects import OraclePackage
from rhosocial.activerecord.backend.impl.oracle.expression.statements.ddl.type import (
    OracleTypeAttribute,
)
from rhosocial.activerecord.backend.impl.oracle.expression_registry import ORACLE_EXPRESSIONS


def _resolve(mapping: Dict[str, str], kind: str) -> Any:
    """Resolve *kind* through a backend's published ``*_EXPRESSIONS`` table."""
    fqn = mapping[kind]
    module, _, name = fqn.rpartition(".")
    return getattr(importlib.import_module(module), name)


def _oracle(kind: str) -> Any:
    return _resolve(ORACLE_EXPRESSIONS, kind)


def _clickhouse(kind: str) -> Any:
    return _resolve(CLICKHOUSE_EXPRESSIONS, kind)


def _table() -> Table:
    return Table(None, "t")


def _view() -> MaterializedView:
    return MaterializedView(None, "v")


def _function() -> Function:
    return Function(None, "f")


def _procedure() -> Procedure:
    return Procedure(None, "p")


def _routine() -> RoutineObject:
    return RoutineObject(None, "r")


def _sequence() -> Sequence:
    return Sequence(None, "s")


def _synonym() -> Synonym:
    return Synonym(None, "s")


def _trigger() -> Trigger:
    return Trigger(None, "tr")


def _type() -> Type:
    return Type(None, "t")


def _partition() -> PartitionDefinitionExpression:
    return PartitionDefinitionExpression(None, "p")


def _query() -> QueryStatement:
    return QueryStatement(None, select=[])


BODY = "BEGIN NULL; END;"


# ---------------------------------------------------------------------------
# Oracle (36 kinds)
# ---------------------------------------------------------------------------
def seed_oracle_partition_maintenance():
    return _oracle("oracle_partition_maintenance_expression")(None, _table())


def seed_oracle_add_partition():
    return _oracle("oracle_add_partition_statement")(None, _table(), _partition())


def seed_oracle_alter_type_element_type():
    return _oracle("oracle_alter_type_element_type_action")(None, "NUMBER")


def seed_oracle_alter_type_limit():
    return _oracle("oracle_alter_type_limit_action")(None, 1)


def seed_oracle_analyze():
    return _oracle("oracle_analyze_statement")(None, _table(), "COMPUTE STATISTICS")


def seed_oracle_column_definition():
    return _oracle("oracle_column_definition")(None, "c", IntegerType())


def seed_oracle_comment_on():
    return _oracle("oracle_comment_on_statement")(None, "TABLE", _table(), "x")


def seed_oracle_create_function():
    return _oracle("oracle_create_function_statement")(None, _function(), "NUMBER", BODY)


def seed_oracle_create_mv_log():
    return _oracle("oracle_create_materialized_view_log_statement")(None, _table(), with_rowid=True)


def seed_oracle_create_mv():
    return _oracle("oracle_create_materialized_view_statement")(None, _view(), _query())


def seed_oracle_create_package_body():
    return _oracle("oracle_create_package_body_statement")(None, OraclePackage(None, "pkg"), BODY)


def seed_oracle_create_package():
    return _oracle("oracle_create_package_statement")(None, OraclePackage(None, "pkg"), BODY)


def seed_oracle_create_procedure():
    return _oracle("oracle_create_procedure_statement")(None, _procedure(), BODY)


def seed_oracle_create_sequence():
    return _oracle("oracle_create_sequence_statement")(None, _sequence())


def seed_oracle_create_synonym():
    return _oracle("oracle_create_synonym_statement")(None, _synonym(), _table())


def seed_oracle_create_type_body():
    return _oracle("oracle_create_type_body_statement")(None, _type(), BODY)


def seed_oracle_disable_trigger():
    return _oracle("oracle_disable_trigger_statement")(None, _trigger())


def seed_oracle_drop_mv():
    return _oracle("oracle_drop_materialized_view_statement")(None, _view())


def seed_oracle_drop_partition():
    return _oracle("oracle_drop_partition_statement")(None, _table(), "p")


def seed_oracle_drop_routine():
    return _oracle("oracle_drop_routine_statement")(None, "PROCEDURE", _procedure())


def seed_oracle_drop_sequence():
    return _oracle("oracle_drop_sequence_statement")(None, _sequence())


def seed_oracle_drop_synonym():
    return _oracle("oracle_drop_synonym_statement")(None, _synonym())


def seed_oracle_drop_type_body_expression():
    return _oracle("oracle_drop_type_body_expression")(None, _type())


def seed_oracle_drop_type_body_statement():
    return _oracle("oracle_drop_type_body_statement")(None, _type())


def seed_oracle_enable_trigger():
    return _oracle("oracle_enable_trigger_statement")(None, _trigger())


def seed_oracle_exchange_partition():
    return _oracle("oracle_exchange_partition_statement")(
        None, _table(), "p", Table(None, "staging")
    )


def seed_oracle_flashback_table():
    return _oracle("oracle_flashback_table_statement")(None, _table(), to_scn=1)


def seed_oracle_merge_partitions():
    return _oracle("oracle_merge_partitions_statement")(None, _table(), ["p1", "p2"], _partition())


def seed_oracle_move_partition():
    return _oracle("oracle_move_partition_statement")(None, _table(), "p")


def seed_oracle_nested_table_type():
    return _oracle("oracle_nested_table_type_definition")(None, "NUMBER")


def seed_oracle_object_type():
    return _oracle("oracle_object_type_definition")(None, [OracleTypeAttribute("a", "NUMBER")])


def seed_oracle_refresh_mv():
    return _oracle("oracle_refresh_materialized_view_statement")(None, _view())


def seed_oracle_split_partition():
    return _oracle("oracle_split_partition_statement")(
        None,
        _table(),
        "p",
        ["x"],
        [_partition(), PartitionDefinitionExpression(None, "p2")],
    )


def seed_oracle_sqlj_type():
    return _oracle("oracle_sqlj_type_definition")(
        None,
        [OracleTypeAttribute("a", "NUMBER")],
        external_name="ext",
        language="JAVA",
        using_clause="SQLData",
    )


def seed_oracle_truncate_partition():
    return _oracle("oracle_truncate_partition_statement")(None, _table(), "p")


def seed_oracle_varray_type():
    return _oracle("oracle_varray_type_definition")(None, "NUMBER", 10)


# ---------------------------------------------------------------------------
# ClickHouse (16 kinds)
# ---------------------------------------------------------------------------
def seed_clickhouse_array_type():
    return _clickhouse("clickhouse_array_type")(None, element_type=IntegerType())


def seed_clickhouse_call():
    return _clickhouse("clickhouse_call_statement")(None, _routine())


def seed_clickhouse_column_definition():
    return _clickhouse("clickhouse_column_definition")(None, "c", IntegerType())


def seed_clickhouse_create_function():
    return _clickhouse("clickhouse_create_function_statement")(None, _function(), returns="Int32")


def seed_clickhouse_create_mv():
    return _clickhouse("clickhouse_create_materialized_view_statement")(
        None, _view(), _query(), engine="MergeTree"
    )


def seed_clickhouse_create_procedure():
    return _clickhouse("clickhouse_create_procedure_statement")(None, _procedure())


def seed_clickhouse_drop_function():
    return _clickhouse("clickhouse_drop_function_statement")(None, _function())


def seed_clickhouse_drop_mv():
    return _clickhouse("clickhouse_drop_materialized_view_statement")(None, _view())


def seed_clickhouse_drop_procedure():
    return _clickhouse("clickhouse_drop_procedure_statement")(None, _procedure())


def seed_clickhouse_enum16():
    return _clickhouse("clickhouse_enum16_type")(None, values=[("x", 1)])


def seed_clickhouse_enum8():
    return _clickhouse("clickhouse_enum8_type")(None, values=[("x", 1)])


def seed_clickhouse_modify_mv_refresh():
    schedule = ClickHouseRefreshSchedule(None, every="1 DAY")
    return _clickhouse("clickhouse_modify_materialized_view_refresh_statement")(
        None, _view(), schedule
    )


def seed_clickhouse_refresh_mv():
    return _clickhouse("clickhouse_refresh_materialized_view_statement")(None, _view())


def seed_clickhouse_routine():
    return _clickhouse("clickhouse_routine_expression")(None, _routine())


def seed_clickhouse_setting():
    return _clickhouse("clickhouse_setting")(None, "x", 1)


def seed_clickhouse_table_storage_option():
    return _clickhouse("clickhouse_table_storage_option")(
        None, ClickHouseStorageOptionKind.ORDER_BY, value=[Column(None, "x")]
    )


SEEDS: Dict[str, Callable[[], Any]] = {
    # oracle
    "oracle_partition_maintenance_expression": seed_oracle_partition_maintenance,
    "oracle_add_partition_statement": seed_oracle_add_partition,
    "oracle_alter_type_drop_method_action": lambda: _oracle("oracle_alter_type_drop_method_action")(
        None, "x"
    ),
    "oracle_alter_type_element_type_action": seed_oracle_alter_type_element_type,
    "oracle_alter_type_limit_action": seed_oracle_alter_type_limit,
    "oracle_analyze_statement": seed_oracle_analyze,
    "oracle_column_definition": seed_oracle_column_definition,
    "oracle_comment_on_statement": seed_oracle_comment_on,
    "oracle_create_function_statement": seed_oracle_create_function,
    "oracle_create_materialized_view_log_statement": seed_oracle_create_mv_log,
    "oracle_create_materialized_view_statement": seed_oracle_create_mv,
    "oracle_create_package_body_statement": seed_oracle_create_package_body,
    "oracle_create_package_statement": seed_oracle_create_package,
    "oracle_create_procedure_statement": seed_oracle_create_procedure,
    "oracle_create_sequence_statement": seed_oracle_create_sequence,
    "oracle_create_synonym_statement": seed_oracle_create_synonym,
    "oracle_create_type_body_statement": seed_oracle_create_type_body,
    "oracle_disable_trigger_statement": seed_oracle_disable_trigger,
    "oracle_drop_materialized_view_statement": seed_oracle_drop_mv,
    "oracle_drop_partition_statement": seed_oracle_drop_partition,
    "oracle_drop_routine_statement": seed_oracle_drop_routine,
    "oracle_drop_sequence_statement": seed_oracle_drop_sequence,
    "oracle_drop_synonym_statement": seed_oracle_drop_synonym,
    "oracle_drop_type_body_expression": seed_oracle_drop_type_body_expression,
    "oracle_drop_type_body_statement": seed_oracle_drop_type_body_statement,
    "oracle_enable_trigger_statement": seed_oracle_enable_trigger,
    "oracle_exchange_partition_statement": seed_oracle_exchange_partition,
    "oracle_flashback_table_statement": seed_oracle_flashback_table,
    "oracle_merge_partitions_statement": seed_oracle_merge_partitions,
    "oracle_move_partition_statement": seed_oracle_move_partition,
    "oracle_nested_table_type_definition": seed_oracle_nested_table_type,
    "oracle_object_type_definition": seed_oracle_object_type,
    "oracle_refresh_materialized_view_statement": seed_oracle_refresh_mv,
    "oracle_split_partition_statement": seed_oracle_split_partition,
    "oracle_sqlj_type_definition": seed_oracle_sqlj_type,
    "oracle_truncate_partition_statement": seed_oracle_truncate_partition,
    "oracle_varray_type_definition": seed_oracle_varray_type,
    # clickhouse
    "clickhouse_array_type": seed_clickhouse_array_type,
    "clickhouse_call_statement": seed_clickhouse_call,
    "clickhouse_column_definition": seed_clickhouse_column_definition,
    "clickhouse_create_function_statement": seed_clickhouse_create_function,
    "clickhouse_create_materialized_view_statement": seed_clickhouse_create_mv,
    "clickhouse_create_procedure_statement": seed_clickhouse_create_procedure,
    "clickhouse_drop_function_statement": seed_clickhouse_drop_function,
    "clickhouse_drop_materialized_view_statement": seed_clickhouse_drop_mv,
    "clickhouse_drop_procedure_statement": seed_clickhouse_drop_procedure,
    "clickhouse_enum16_type": seed_clickhouse_enum16,
    "clickhouse_enum8_type": seed_clickhouse_enum8,
    "clickhouse_modify_materialized_view_refresh_statement": seed_clickhouse_modify_mv_refresh,
    "clickhouse_refresh_materialized_view_statement": seed_clickhouse_refresh_mv,
    "clickhouse_routine_expression": seed_clickhouse_routine,
    "clickhouse_setting": seed_clickhouse_setting,
    "clickhouse_table_storage_option": seed_clickhouse_table_storage_option,
}


#: Kinds from the gap list that cannot be seeded without a CORE change.
BLOCKED = {
    "oracle_alter_type_drop_method_action": (
        "constructor parameter 'kind' shadows the kind() classmethod; "
        "serialize() raises TypeError: 'NoneType' object is not callable"
    ),
    "clickhouse_clear_in_partition_statement": (
        "constructor parameter 'kind' shadows the kind() classmethod; "
        "serialize() raises TypeError: 'str' object is not callable"
    ),
    "clickhouse_modify_constraint_statement": (
        "constructor parameter 'kind' shadows the kind() classmethod; "
        "serialize() raises TypeError: 'str' object is not callable"
    ),
}


def registry_for(backend: str) -> ExpressionRegistry:
    """The same core+own frozen registry ``golden_vector_full`` builds."""
    module = importlib.import_module(
        f"rhosocial.activerecord.backend.impl.{backend}.expression_registry"
    )
    own = vars(module).get(f"{backend.upper()}_EXPRESSIONS") or {}
    return ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, own)).freeze()


def validate(kind: str, node: Any, registry: ExpressionRegistry) -> str:
    """Return the stable JSON text, or raise the exact round-trip failure."""
    text = encode(serialize(node))
    json.loads(text)
    rebuilt = deserialize(json.loads(text), registry=registry)
    again = encode(serialize(rebuilt))
    if again != text:
        raise ValueError(f"{kind}: byte mismatch\n first: {text}\n again: {again}")
    return text


def validate_all() -> Dict[str, str]:
    """Validate every seed; report all failures in one pass."""
    registries = {name: registry_for(name) for name in ("oracle", "clickhouse")}
    results: Dict[str, str] = {}
    failures: Dict[str, str] = {}
    for kind, factory in sorted(SEEDS.items()):
        backend = (
            "oracle" if kind.startswith("oracle") or kind.startswith("_oracle") else "clickhouse"
        )
        try:
            results[kind] = validate(kind, factory(), registries[backend])
        except Exception as exc:  # noqa: BLE001 - report every failure
            failures[kind] = f"{type(exc).__name__}: {exc}"
    if failures:
        print(f"FAILED {len(failures)}/{len(SEEDS)}:")
        for kind, error in failures.items():
            print(f"  {kind}: {error}")
    else:
        print(f"OK {len(results)}/{len(SEEDS)} seeds round-trip byte-identically")
    return results


if __name__ == "__main__":
    validate_all()
