# scripts/golden_seeds_sqlite_mariadb_sqlserver.py
"""Manual constructor seeds for the SQLite, MariaDB and SQL Server gap kinds.

The generic factory in ``golden_vector_full`` and the candidate search in
``golden_vector_seeds_auto`` cannot build these nodes: their constructors need
real ``Table``/``DataType``/pattern children, which the automatic pools never
offer. Here each seed resolves its class from the backend's own
``*_EXPRESSIONS`` mapping and returns a node that is constructible and
byte-round-trippable. Content is deliberately minimal -- only the wire shape
matters. Four further kinds cannot be seeded at all; see ``UNSOLVED``.
"""

import importlib
import json
from typing import Any, Callable, Dict, Tuple

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.types.integer import IntegerType
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)

_BACKENDS = ("sqlite", "mariadb", "sqlserver")
_OWN: Dict[str, Dict[str, str]] = {}
_REGISTRIES: Dict[str, ExpressionRegistry] = {}

for _backend in _BACKENDS:
    _module = importlib.import_module(
        f"rhosocial.activerecord.backend.impl.{_backend}.expression_registry"
    )
    _own = vars(_module)[f"{_backend.upper()}_EXPRESSIONS"]
    _OWN[_backend] = _own
    _REGISTRIES[_backend] = ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, _own)).freeze()


def _owner(kind: str) -> str:
    """The backend that declares *kind* (one kind belongs to one backend)."""
    for name, own in _OWN.items():
        if kind in own:
            return name
    raise KeyError(f"not a sqlite/mariadb/sqlserver kind: {kind}")


def _class(kind: str) -> type:
    """Resolve a class by kind from a backend's ``*_EXPRESSIONS`` mapping."""
    fqn = _OWN[_owner(kind)][kind]
    module_name, _, class_name = fqn.rpartition(".")
    return getattr(importlib.import_module(module_name), class_name)


def _node(kind: str, *args: Any, **kwargs: Any) -> Any:
    """Construct a mapped node unbound (``dialect=None``)."""
    return _class(kind)(None, *args, **kwargs)


def _table() -> Table:
    return Table(None, "t")


def _graph_pattern() -> Any:
    start = _node("sqlserver_graph_node_ref", "Person")
    return _node("sqlserver_graph_pattern", start)


def _sqlserver_column() -> Any:
    return _node("sqlserver_column_definition", "c", IntegerType(None))


SEEDS: Dict[str, Callable[[], Any]] = {
    # SQLite -- every constructor insists on a real Table child.
    "sqlite_create_virtual_table_statement": lambda: _node(
        "sqlite_create_virtual_table_statement", "fts5", _table(), ["c"], {}
    ),
    "sqlite_drop_virtual_table_statement": lambda: _node(
        "sqlite_drop_virtual_table_statement", _table()
    ),
    "sqlite_fts5_create_virtual_table": lambda: _node(
        "sqlite_fts5_create_virtual_table", _table(), ["c"]
    ),
    "sqlite_fts5_highlight_expression": lambda: _node(
        "sqlite_fts5_highlight_expression", _table(), "c"
    ),
    "sqlite_fts5_rank_expression": lambda: _node("sqlite_fts5_rank_expression", _table()),
    "sqlite_fts5_snippet_expression": lambda: _node(
        "sqlite_fts5_snippet_expression", _table(), "c"
    ),
    "sqlite_geopoly_area_expression": lambda: _node("sqlite_geopoly_area_expression", _table()),
    "sqlite_geopoly_contains_expression": lambda: _node(
        "sqlite_geopoly_contains_expression", _table(), 1.0, 2.0
    ),
    "sqlite_geopoly_create_virtual_table": lambda: _node(
        "sqlite_geopoly_create_virtual_table", _table()
    ),
    "sqlite_r_tree_create_virtual_table": lambda: _node(
        "sqlite_r_tree_create_virtual_table", _table()
    ),
    "sqlite_r_tree_range_query": lambda: _node("sqlite_r_tree_range_query", _table(), [(1.0, 2.0)]),
    # MariaDB -- DataType and relation children are mandatory.
    "mariadb_column_definition": lambda: _node(
        "mariadb_column_definition", "c", _node("mariadb_int_type")
    ),
    "mariadb_exchange_partition_statement": lambda: _node(
        "mariadb_exchange_partition_statement", _table(), "p0", _table()
    ),
    "mariadb_show_columns_statement": lambda: _node("mariadb_show_columns_statement", "t"),
    "mariadb_show_create_table_statement": lambda: _node(
        "mariadb_show_create_table_statement", "t"
    ),
    "mariadb_show_create_trigger_statement": lambda: _node(
        "mariadb_show_create_trigger_statement", "trg"
    ),
    "mariadb_show_create_view_statement": lambda: _node("mariadb_show_create_view_statement", "t"),
    "mariadb_show_index_statement": lambda: _node("mariadb_show_index_statement", "t"),
    "mariadb_show_relation_expression": lambda: _node("mariadb_show_relation_expression", "t"),
    # SQL Server -- DataType / graph-pattern children are mandatory.
    "sqlserver_alias_type_definition": lambda: _node(
        "sqlserver_alias_type_definition", IntegerType(None)
    ),
    "sqlserver_column_definition": lambda: _sqlserver_column(),
    "sqlserver_graph_pseudo_column": lambda: _node("sqlserver_graph_pseudo_column", "$node_id"),
    "sqlserver_match_predicate": lambda: _node("sqlserver_match_predicate", [_graph_pattern()]),
    "sqlserver_table_type_definition": lambda: _node(
        "sqlserver_table_type_definition", [_sqlserver_column()]
    ),
}

# Kinds whose constructor stores ``kind`` as an instance attribute. That
# attribute shadows ``BaseExpression.kind()``, so ``serialize`` itself raises
# before any artifact exists (and a JSON round-trip yields a plain scalar,
# which cannot be made callable by a seed). Fixing them needs a change to the
# shipped classes, not a constructor input.
UNSOLVED: Dict[str, str] = {
    "mariadb_routine_query": "kind=None shadows BaseExpression.kind(); serialize raises "
    "TypeError: 'NoneType' object is not callable",
    "sql_server_rename_object_statement": "kind='OBJECT' shadows BaseExpression.kind(); "
    "serialize raises TypeError: 'str' object is not callable",
    "sqlserver_as_graph_table_expression": "kind=SQLServerGraphTableKind shadows "
    "BaseExpression.kind(); serialize raises TypeError: 'SQLServerGraphTableKind' object "
    "is not callable",
    "sqlserver_drop_routine_statement": "kind='PROCEDURE' shadows BaseExpression.kind(); "
    "serialize raises TypeError: 'str' object is not callable",
}


def validate(kind: str) -> Tuple[bool, str]:
    """serialize -> JSON -> deserialize -> serialize; return (identical, detail)."""
    text = json.dumps(serialize(SEEDS[kind]()), separators=(",", ":"), ensure_ascii=False)
    json.loads(text)
    rebuilt = deserialize(json.loads(text), registry=_REGISTRIES[_owner(kind)])
    again = json.dumps(serialize(rebuilt), separators=(",", ":"), ensure_ascii=False)
    return text == again, text if text == again else f"{text}\n!=\n{again}"


def validate_all() -> Dict[str, Tuple[bool, str]]:
    report = {}
    for kind in sorted(SEEDS):
        try:
            report[kind] = validate(kind)
        except Exception as exc:  # noqa: BLE001 - validation reports every refusal
            report[kind] = (False, f"{type(exc).__name__}: {exc}")
    return report


if __name__ == "__main__":
    results = validate_all()
    passed = sum(ok for ok, _ in results.values())
    print(f"seeds: {len(results)}, round-trip passed: {passed}, failed: {len(results) - passed}")
    for kind, (ok, detail) in results.items():
        if not ok:
            print(f"  FAIL {kind}: {detail}")
    print(f"unsolved kinds: {len(UNSOLVED)}")
    for kind, blocker in sorted(UNSOLVED.items()):
        print(f"  BLOCKED {kind}: {blocker}")
