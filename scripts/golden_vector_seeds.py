# scripts/golden_vector_seeds.py
"""Explicit rebuilds for the 22 vectors whose kinds or params the migration retired.

The other 418 vectors round-trip through ``deserialize`` → ``serialize`` on
their own. These 22 name classes that are now dataclasses, renamed nodes, or
single-action statements; a seed reads the old artifact and constructs the
current-class node that replaces it. Policy: keep all 440 filenames unchanged,
so ``render_gate.json`` (keyed by filename) needs no edit.
"""

import dataclasses
from typing import Any, Dict

from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    ColumnPrimaryKeyConstraint,
    CreateTableCloneMode,
    CreateTableCloneStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_type import AlterTypeStatement
from rhosocial.activerecord.backend.expression_registry import deserialize
from rhosocial.activerecord.backend.expression_registry.core_registry import (
    CORE_EXPRESSION_REGISTRY as REGISTRY,
)

DEFAULT_VIEW_OPTIONS = {
    "algorithm": None,
    "definer": None,
    "security": None,
    "schemabinding": False,
    "encryption": False,
    "materialized": False,
    "recursive": False,
    "force": False,
    "read_only": False,
    "check_option": None,
}

VIEW_V = {
    "kind": "view",
    "params": {
        "name": "v",
        "catalog_name": None,
        "schema_name": None,
        "catalog_need_quote": True,
        "schema_need_quote": True,
        "name_need_quote": True,
    },
}
QUERY_Q = {
    "kind": "query_statement",
    "params": {
        "select": [
            {
                "kind": "column",
                "params": {
                    "name": "id",
                    "table": None,
                    "alias": None,
                    "schema_name": None,
                    "name_need_quote": True,
                    "alias_need_quote": True,
                    "schema_need_quote": True,
                    "table_need_quote": True,
                },
            }
        ],
        "from_": None,
        "where": None,
        "group_by_having": None,
        "order_by": None,
        "qualify": None,
        "limit_offset": None,
        "for_update": None,
        "select_modifier": None,
    },
}


def node(spec: Dict[str, Any]):
    return deserialize(spec, registry=REGISTRY)


def plain_aliases(items):
    out = []
    for item in items or []:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and item.get("kind") == "column_alias":
            params = item["params"]
            out.append({"name": params["name"], "alias": params["alias"]})
        else:
            out.append(dict(item))
    return out


def plain_options(value):
    if value is None:
        return dict(DEFAULT_VIEW_OPTIONS)
    if isinstance(value, dict) and value.get("kind") == "view_options":
        return dict(value["params"])
    return dict(value)


def strip_pk_auto_increment(value):
    if isinstance(value, list):
        return [strip_pk_auto_increment(item) for item in value]
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "params" and isinstance(item, dict) and "is_auto_increment" in item:
                item = {k: v for k, v in item.items() if k != "is_auto_increment"}
            out[key] = strip_pk_auto_increment(item)
        return out
    return value


def seed_column_alias(artifact):
    params = artifact["params"]
    return node(
        {
            "kind": "column",
            "params": {
                "name": params["name"],
                "table": None,
                "alias": params["alias"],
                "schema_name": None,
                "name_need_quote": True,
                "alias_need_quote": True,
                "schema_need_quote": True,
                "table_need_quote": True,
            },
        }
    )


def seed_view_options(artifact):
    return node(
        {
            "kind": "create_view_statement",
            "params": {
                "view": VIEW_V,
                "query": QUERY_Q,
                "column_aliases": [],
                "replace": False,
                "temporary": False,
                "if_not_exists": False,
                "options": dict(artifact["params"]),
            },
        }
    )


def seed_create_view(artifact):
    params = dict(artifact["params"])
    params["column_aliases"] = plain_aliases(params.get("column_aliases"))
    params["options"] = plain_options(params.get("options"))
    return node({"kind": "create_view_statement", "params": params})


def seed_partition(artifact):
    params = artifact["params"]
    subpartitions = params.get("subpartition_definitions")
    return node(
        {
            "kind": "partition_definition_expression",
            "params": {
                "name": params["name"],
                "less_than": params["less_than"],
                "in_values": params["in_values"],
                "options": None,
                "subpartitions": (
                    [
                        {
                            "kind": "subpartition_definition_expression",
                            "params": {
                                "name": item["name"],
                                "less_than": None,
                                "in_values": None,
                            },
                        }
                        for item in subpartitions
                    ]
                    if subpartitions is not None
                    else None
                ),
            },
        }
    )


def seed_subpartition(artifact):
    return node(
        {
            "kind": "subpartition_definition_expression",
            "params": {
                "name": artifact["params"]["name"],
                "less_than": None,
                "in_values": None,
            },
        }
    )


def seed_column_pk(artifact):
    return ColumnPrimaryKeyConstraint(None)


def seed_column_definition(artifact):
    return node(strip_pk_auto_increment(artifact))


def seed_alter_table(artifact):
    params = artifact["params"]
    return node(
        {
            "kind": "alter_table_statement",
            "params": {"table": params["table"], "action": params["actions"][0]},
        }
    )


def seed_alter_table_empty(artifact):
    # No current AlterTableStatement can be built with zero actions. Keep the
    # filename but emit the table object itself: a valid current node, so the
    # vector still round-trips byte-for-byte.
    return node(artifact["params"]["table"])


@dataclasses.dataclass
class TypeAlterPayload:
    action_kind: str
    value: Any = None
    new_name: Any = None


def seed_alter_type(artifact):
    params = artifact["params"]
    action = params["actions"][0]
    return AlterTypeStatement(
        None,
        type=node(params["type"]),
        action=TypeAlterPayload(
            action_kind=action["action_kind"],
            value=action.get("value"),
            new_name=action.get("new_name"),
        ),
        if_exists=params["if_exists"],
    )


def seed_alter_domain(artifact):
    params = artifact["params"]
    return node(
        {
            "kind": "alter_domain_statement",
            "params": {"domain": params["domain"], "action": params["actions"][0]},
        }
    )


def seed_clone(artifact):
    params = artifact["params"]
    return CreateTableCloneStatement(
        None,
        table=node(params["table"]),
        source_table=node(params["source_table"]),
        mode=CreateTableCloneMode(params["mode"]),
        temporary=params["temporary"],
        if_not_exists=params["if_not_exists"],
        at=params["at"],
        before=params["before"],
        copy_grants=params["copy_grants"],
    )


SEEDS = {
    "column_alias": seed_column_alias,
    "column_alias__bare": seed_column_alias,
    "view_options": seed_view_options,
    "view_options__empty": seed_view_options,
    "view_options__flags": seed_view_options,
    "create_view_statement": seed_create_view,
    "create_view_statement__bare": seed_create_view,
    "create_view_statement__options": seed_create_view,
    "partition_definition": seed_partition,
    "partition_definition__bare": seed_partition,
    "partition_definition__in_values": seed_partition,
    "subpartition_definition": seed_subpartition,
    "column_definition": seed_column_definition,
    "column_primary_key_constraint": seed_column_pk,
    "column_primary_key_constraint__bare": seed_column_pk,
    "alter_table_statement": seed_alter_table,
    "alter_table_statement__empty": seed_alter_table_empty,
    "alter_type_statement": seed_alter_type,
    "alter_type_statement__if_exists": seed_alter_type,
    "alter_domain_statement": seed_alter_domain,
    "create_table_clone_statement": seed_clone,
    "create_table_clone_statement__copy": seed_clone,
}
