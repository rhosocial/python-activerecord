# tests/rhosocial/activerecord_test/feature/expression/test_query_kinds.py
"""The read-only kind preset: derived, complete for a query, closed to writes.

``QueryExpressionKinds``/``QUERY_KINDS`` publish the DQL half of the codec's
decision -- which kinds an untrusted channel may name. The tests pin the three
properties that make it usable as a published surface:

* it is *derived* from the registry (every family module imports, every kind is
  registered, deriving twice yields the same value), not transcribed;
* every statement-writing kind -- DML, DDL, TCL, ``EXPLAIN``, raw SQL -- is
  refused by name with the codec's own error;
* everything a simple join + aggregate + ``IN`` plan needs is admitted, and the
  artifact renders once decoded.
"""

import importlib
import json

import pytest

from rhosocial.activerecord.backend.expression.bases.bases import RenderDialect
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.functions.aggregate import CountFunction
from rhosocial.activerecord.backend.expression.introspection.introspection import (
    IntrospectionExpression,
)
from rhosocial.activerecord.backend.expression.objects.relation import Table
from rhosocial.activerecord.backend.expression.predicates.predicates import (
    ComparisonPredicate,
    InPredicate,
)
from rhosocial.activerecord.backend.expression.query_parts.query_parts import (
    ForUpdateClause,
    GroupByHavingClause,
    JoinClause,
    LimitOffsetClause,
    OrderByClause,
)
from rhosocial.activerecord.backend.expression.sources.relation import NamedRelationRef
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AlterTableAction,
    AlterTableStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_domain import (
    DomainAlterAction,
)
from rhosocial.activerecord.backend.expression.statements.ddl_index import (
    CreateIndexStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_partition import (
    PartitionClause,
)
from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    ColumnClause,
    ColumnConstraintBranch,
    CreateTableStatement,
    DropTableStatement,
    TableConstraintBranch,
)
from rhosocial.activerecord.backend.expression.statements.ddl_truncate import (
    TruncateStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_view import (
    CreateViewStatement,
)
from rhosocial.activerecord.backend.expression.statements.dml import (
    DeleteStatement,
    InsertDataSource,
    InsertStatement,
    MergeStatement,
    UpdateStatement,
)
from rhosocial.activerecord.backend.expression.statements.dql import QueryStatement
from rhosocial.activerecord.backend.expression.statements.explain import (
    ExplainStatement,
)
from rhosocial.activerecord.backend.expression.statements.transaction import (
    BeginTransactionStatement,
    CommitStatement,
    TransactionStatement,
)
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSION_REGISTRY,
    QUERY_KINDS,
    ExpressionDeserializationError,
    ExpressionSerializer,
    QueryExpressionKinds,
    deserialize,
    serialize,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect

#: Statement classes whose rendering writes, defines or ends something. A preset
#: for an untrusted read-only channel must refuse every one of them.
WRITING_STATEMENT_CLASSES = (
    InsertStatement,
    UpdateStatement,
    DeleteStatement,
    MergeStatement,
    CreateTableStatement,
    DropTableStatement,
    AlterTableStatement,
    TruncateStatement,
    CreateViewStatement,
    CreateIndexStatement,
    BeginTransactionStatement,
    CommitStatement,
    ExplainStatement,
)

#: Semantic bases every writing-side node family inherits. An admitted kind may
#: not be a subclass of any of them, which is the structural half of "no DML, no
#: DDL" -- it would catch a writing node that were ever put in an admitted
#: module.
WRITING_BASES = (
    TransactionStatement,
    AlterTableAction,
    DomainAlterAction,
    ColumnClause,
    ColumnConstraintBranch,
    TableConstraintBranch,
    PartitionClause,
    InsertDataSource,
    IntrospectionExpression,
)

#: Module families that hold writing statements. A family is admitted by module,
#: so this is the guard that a future family does not slip in by name.
WRITING_MODULE_PREFIXES = (
    "rhosocial.activerecord.backend.expression.statements.dml",
    "rhosocial.activerecord.backend.expression.statements.ddl",
    "rhosocial.activerecord.backend.expression.statements.transaction",
    "rhosocial.activerecord.backend.expression.statements.explain",
    "rhosocial.activerecord.backend.expression.statements.graph",
    "rhosocial.activerecord.backend.expression.introspection",
)


def build_join_aggregate_in_plan(dialect):
    """A join + aggregate + IN plan, the ordinary shape a Text2SQL front end emits."""
    users = NamedRelationRef(dialect, Table(dialect, "users"), alias="u")
    orders = NamedRelationRef(dialect, Table(dialect, "orders"), alias="o")
    join = JoinClause(
        dialect,
        left_table=users,
        right_table=orders,
        join_type="INNER JOIN",
        condition=ComparisonPredicate(
            dialect,
            "=",
            Column(dialect, "id", "u"),
            Column(dialect, "user_id", "o"),
        ),
    )
    count = CountFunction(dialect, Column(dialect, "id", "o"))
    return QueryStatement(
        dialect,
        select=[Column(dialect, "region", "u"), count],
        from_=join,
        where=InPredicate(
            dialect,
            Column(dialect, "status", "o"),
            [Parameter(dialect, "paid"), Parameter(dialect, "open")],
        ),
        group_by_having=GroupByHavingClause(
            dialect,
            group_by=[Column(dialect, "region", "u")],
            having=count > Parameter(dialect, 5),
        ),
        order_by=OrderByClause(dialect, expressions=[(count, "DESC")]),
        limit_offset=LimitOffsetClause(dialect, limit=10),
    )


def node_kinds(artifact):
    """Every kind named anywhere in a serialized artifact."""
    found = set()
    if isinstance(artifact, dict):
        if set(artifact) == {"kind", "params"}:
            found.add(artifact["kind"])
        for value in artifact.values():
            found |= node_kinds(value)
    elif isinstance(artifact, list):
        for value in artifact:
            found |= node_kinds(value)
    return found


@pytest.fixture
def dummy_dialect():
    return DummyDialect()


@pytest.fixture
def plan(dummy_dialect):
    return build_join_aggregate_in_plan(dummy_dialect)


class TestPresetDerivation:
    """The preset is a rule over the registry, not a transcribed class list."""

    def test_every_family_module_imports(self):
        for module, purpose in QueryExpressionKinds.FAMILIES:
            imported = importlib.import_module(module)
            assert imported.__name__ == module
            assert purpose  # each family states what it holds

    def test_every_preset_kind_is_registered_and_resolvable(self):
        registered = set(CORE_EXPRESSION_REGISTRY.node_kinds())
        assert set(QUERY_KINDS.kinds) <= registered
        for kind in QUERY_KINDS:
            assert CORE_EXPRESSION_REGISTRY.resolve_node(kind).kind() == kind

    def test_derivation_is_deterministic(self):
        assert QueryExpressionKinds.derive() == QUERY_KINDS
        assert tuple(QUERY_KINDS.kinds) == tuple(sorted(QUERY_KINDS.kinds))
        assert len(QUERY_KINDS) > 200  # the DQL half of the table, not a stub

    def test_every_excluded_kind_is_a_real_family_member(self):
        """The exclusions are exceptions to the rule, not disguised family changes."""
        families = tuple(module for module, _ in QueryExpressionKinds.FAMILIES)
        for kind in QueryExpressionKinds.EXCLUDED_KINDS:
            assert kind in CORE_EXPRESSION_REGISTRY.node_kinds()
            module = CORE_EXPRESSION_REGISTRY.resolve_node(kind).__module__
            assert any(
                module == family or module.startswith(family + ".") for family in families
            ), kind
            assert kind not in QUERY_KINDS


class TestPresetRefusesWrites:
    """The contract: untrusted input may name DQL kinds and nothing that writes."""

    def test_every_writing_statement_kind_is_outside_the_preset(self):
        for statement in WRITING_STATEMENT_CLASSES:
            kind = statement.kind()
            assert kind in CORE_EXPRESSION_REGISTRY.node_kinds()
            assert kind not in QUERY_KINDS

    def test_no_admitted_kind_is_a_writing_side_node(self):
        for kind in QUERY_KINDS:
            expression_class = CORE_EXPRESSION_REGISTRY.resolve_node(kind)
            assert not issubclass(expression_class, WRITING_BASES), kind
            module = expression_class.__module__
            assert not any(
                module == prefix or module.startswith(prefix + ".")
                for prefix in WRITING_MODULE_PREFIXES
            ), kind

    def test_the_dql_statements_themselves_are_admitted(self):
        assert "query_statement" in QUERY_KINDS
        assert "set_operation_statement" in QUERY_KINDS

    @pytest.mark.parametrize(
        "kind",
        ["insert_statement", "update_statement", "create_table_statement", "raw_sql"],
    )
    def test_dml_ddl_and_raw_sql_are_refused_by_name(self, kind):
        reader = QUERY_KINDS.serializer()
        with pytest.raises(ExpressionDeserializationError) as failure:
            reader.deserialize({"kind": kind, "params": {}})
        assert kind in str(failure.value)
        # A registry narrowed by the preset answers the same way at the lower layer.
        with pytest.raises(ExpressionDeserializationError) as lower:
            deserialize({"kind": kind, "params": {}}, registry=QUERY_KINDS.registry())
        assert kind in str(lower.value)
        # Narrowing a read is a copy: the source keeps every kind, the view keeps
        # exactly the preset's.
        assert set(QUERY_KINDS.registry().node_kinds()) == set(QUERY_KINDS.kinds)
        assert len(CORE_EXPRESSION_REGISTRY.node_kinds()) > len(QUERY_KINDS.registry().node_kinds())

    def test_raw_sql_is_absent_from_core_registry_as_well(self):
        assert "raw_sql" not in CORE_EXPRESSION_REGISTRY.node_kinds()
        assert "raw_sql_predicate" not in CORE_EXPRESSION_REGISTRY.node_kinds()

    def test_for_update_is_refused_even_though_its_family_is_admitted(self):
        dialect = DummyDialect()
        artifact = serialize(
            ForUpdateClause(dialect, of_columns=[Column(dialect, "id")], nowait=True)
        )
        assert artifact["kind"] == "for_update_clause"
        with pytest.raises(ExpressionDeserializationError) as failure:
            QUERY_KINDS.serializer().deserialize(artifact)
        assert "for_update_clause" in str(failure.value)
        # The family rule alone would have admitted it; the exclusion is what
        # refuses it, and the clause is still a registered kind.
        assert "for_update_clause" in CORE_EXPRESSION_REGISTRY.node_kinds()
        assert "for_update_clause" not in QUERY_KINDS


class TestPresetCoversAQuery:
    """A read-only artifact decodes, renders, and is complete by kind."""

    def test_the_preset_covers_each_promised_family(self):
        """Every shape the contract promises is present, sampled by family."""
        promised = {
            # query statements and sources
            "query_statement",
            "set_operation_statement",
            "with_statement",
            "cte_clause",
            "table",
            "column",
            "subquery",
            "derived_table_source",
            # predicates and operators
            "comparison_predicate",
            "logical_predicate",
            "in_predicate",
            "between_predicate",
            "like_predicate",
            "is_null_predicate",
            "arithmetic_operation",
            "parenthesized_expression",
            # functions: aggregate, scalar, cast, case, window
            "count_function",
            "sum_function",
            "avg_function",
            "coalesce_function",
            "cast_expression",
            "case_expression",
            "row_number_function",
            "window_specification",
            # clauses
            "join_clause",
            "where_clause",
            "group_by_having_clause",
            "order_by_clause",
            "order_by_item",
            "limit_offset_clause",
            # data types a CAST carries
            "integer_type",
            "var_char_type",
            # FILTER and full-text MATCH
            "filter_clause",
            "fulltext_match",
        }
        assert promised <= set(QUERY_KINDS.kinds)

    def test_join_aggregate_in_plan_needs_no_kind_outside_the_preset(self, plan):
        needed = node_kinds(serialize(plan))
        expected = {
            "query_statement",
            "join_clause",
            "named_relation_ref",
            "table",
            "column",
            "comparison_predicate",
            "in_predicate",
            "count_function",
            "where_clause",
            "group_by_having_clause",
            "order_by_clause",
            "limit_offset_clause",
            "parameter",
        }
        assert expected <= needed
        assert needed <= set(QUERY_KINDS.kinds)

    def test_artifact_decodes_and_renders(self, plan, dummy_dialect):
        artifact = serialize(plan)
        text = json.dumps(artifact)
        restored = ExpressionSerializer(allowed_types=QUERY_KINDS.kinds).deserialize(
            json.loads(text)
        )
        with RenderDialect(dummy_dialect):
            sql, params = restored.to_sql()
        assert sql == (
            'SELECT "u"."region", COUNT("o"."id") '
            'FROM "users" AS "u" INNER JOIN "orders" AS "o" '
            'ON "u"."id" = "o"."user_id" '
            'WHERE "o"."status" IN (?, ?) '
            'GROUP BY "u"."region" HAVING COUNT("o"."id") > ? '
            'ORDER BY COUNT("o"."id") DESC LIMIT ?'
        )
        assert params == ("paid", "open", 5, 10)

    def test_preset_serializer_round_trips_the_plan(self, plan):
        artifact = serialize(plan)
        restored = QUERY_KINDS.serializer().deserialize(artifact)
        assert serialize(restored) == artifact
