# tests/rhosocial/activerecord_test/feature/expression/test_serialization_contract.py
"""The serialization contract has no per-node exceptions.

Two structural guarantees are pinned here: a dataclass-valued constructor
parameter round-trips as its declared class, and registry membership follows
concrete ``BaseExpression`` derivation rather than the presence of a formatter.
"""

import importlib
import json
import pkgutil

from rhosocial.activerecord.backend.expression.bases.bases import (
    BaseExpression,
    CategoryBase,
    SQLValue,
)
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.objects.base import SchemaObject
from rhosocial.activerecord.backend.expression.operators.operators import RawSQL, RawSQLPredicate
from rhosocial.activerecord.backend.expression.objects.relation import View
from rhosocial.activerecord.backend.expression.statements.ddl_view import (
    ColumnAlias,
    CreateViewStatement,
    ViewOptions,
)
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSION_REGISTRY,
    CORE_EXPRESSIONS,
    deserialize,
    serialize,
)


def test_dataclass_params_round_trip_as_declared_classes():
    node = CreateViewStatement(
        None,
        view=View(None, "v"),
        query=None,
        column_aliases=[ColumnAlias("c", "a")],
        options=ViewOptions(algorithm="MERGE", check_option="LOCAL"),
    )
    artifact = serialize(node)
    assert artifact["params"]["options"] == {
        "algorithm": "MERGE",
        "definer": None,
        "security": None,
        "schemabinding": False,
        "encryption": False,
        "materialized": False,
        "recursive": False,
        "force": False,
        "read_only": False,
        "check_option": "LOCAL",
    }
    assert artifact["params"]["column_aliases"] == [{"name": "c", "alias": "a"}]

    text = json.dumps(artifact, separators=(",", ":"), ensure_ascii=False)
    rebuilt = deserialize(json.loads(text))
    assert isinstance(rebuilt.options, ViewOptions)
    assert all(isinstance(item, ColumnAlias) for item in rebuilt.column_aliases)
    assert json.dumps(serialize(rebuilt), separators=(",", ":"), ensure_ascii=False) == text


def test_registration_follows_derivation_not_formatter():
    kinds = set(CORE_EXPRESSIONS)
    # A data-only node with no format_method is still a registered kind.
    assert "schema_object" in kinds
    assert SchemaObject.kind() in CORE_EXPRESSION_REGISTRY.node_kinds()
    # A category base is excluded, but its concrete descendants are not.
    assert SQLValue.kind() not in kinds
    assert "column" in kinds
    assert "integer_value" not in kinds  # unified into the `parameter` kind
    assert "parameter" in kinds


def test_registry_is_exactly_all_concrete_nodes_minus_the_named_exceptions():
    """The registration rule has exactly two exclusions, nothing else.

    Every concrete ``BaseExpression`` subclass is a wire kind. Excluded are
    raw SQL nodes (a reader policy: the artifact must not choose SQL text) and
    semantic bases (marked by inheriting ``CategoryBase`` directly). Abstract
    classes cannot be instantiated, so they are not nodes to register.
    """
    package = "rhosocial.activerecord.backend.expression"
    root = importlib.import_module(package)
    expected = set()
    for _, name, _ in pkgutil.walk_packages(root.__path__, package + "."):
        module = importlib.import_module(name)
        for attr in vars(module).values():
            if not isinstance(attr, type) or attr.__module__ != name:
                continue
            if not issubclass(attr, BaseExpression) or attr is BaseExpression:
                continue
            if getattr(attr, "__abstractmethods__", None):
                continue
            if CategoryBase in attr.__bases__ or attr in (RawSQL, RawSQLPredicate):
                continue
            expected.add(attr.kind())

    assert set(CORE_EXPRESSIONS) == expected
    assert RawSQL.kind() not in CORE_EXPRESSIONS
    assert RawSQLPredicate.kind() not in CORE_EXPRESSIONS
    for family in ("introspection", "column_types", "functions"):
        assert any(f".expression.{family}." in fqn for fqn in CORE_EXPRESSIONS.values())


def test_kind_identity_comes_from_the_class():
    """A node storing a parameter named ``kind`` still serializes correctly.

    The codec reads ``type(expr).kind()``; an instance attribute of the same
    name must not be able to replace the node's wire identity.
    """

    class Shadowed(Column):
        def __init__(self, dialect, name="x"):
            super().__init__(dialect, name)
            self.kind = "not-a-method"

    artifact = serialize(Shadowed(None))
    assert artifact["kind"] == "shadowed"
    assert json.loads(json.dumps(artifact))["kind"] == "shadowed"
