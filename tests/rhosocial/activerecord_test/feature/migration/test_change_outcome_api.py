# tests/rhosocial/activerecord_test/feature/migration/test_change_outcome_api.py
"""User-facing schema/partition change outcomes and the shared apply guard.

Fake dialect/backend doubles stand in for real backends: core must classify
every point, refuse to fabricate partition DDL for engine-managed or
unpartitioned backends, and refuse destructive or bundled statements as a last
line of defence before execution.
"""

from __future__ import annotations

import dataclasses
from typing import Optional

import pytest
from support.partition_requests import request_for

from rhosocial.activerecord.backend.dialect import PartitionCapability
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.bases.bases import BaseExpression
from rhosocial.activerecord.backend.expression.objects import Schema, Table
from rhosocial.activerecord.backend.expression.statements import IndexDefinition
from rhosocial.activerecord.backend.expression.statements.ddl_partition import PartitionClause
from rhosocial.activerecord.backend.expression.statements.ddl_schema import (
    DropSchemaStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    DropTableStatement,
    TableConstraint,
    TableUniqueConstraint,
)
from rhosocial.activerecord.backend.expression.statements.ddl_truncate import (
    TruncateStatement,
)
from rhosocial.activerecord.backend.expression.statements.dml import DeleteStatement
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionAddSuggestion,
    PartitionOperation,
    PartitionSchemeChangeSuggestion,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,

)
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionSchemeChangeSuggestionSupport,
)
from rhosocial.activerecord.migration import (
    AsyncMigrationContext,
    MigrationContext,
    PartitionChangeOutcome,
    SchemaChangeOutcome,
)
from rhosocial.activerecord.model import ActiveRecord

# -- Doubles -----------------------------------------------------------------


class _Expr(BaseExpression):
    """Minimal real expression node, acceptable to the raw outcome consumer."""

    def __init__(self, sql, kind=None):
        super().__init__(None)
        self.sql = sql
        self.kind = kind

    def to_sql(self):
        return self.sql, ()


class _MultiActionStatement:
    def __init__(self, *actions):
        self.actions = list(actions)

    def to_sql(self):
        return "MULTI", ()


class _Base(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "events"

    id: Optional[int] = None
    created_at: str = ""


class _Changed(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "events"

    __table_indexes__ = [IndexDefinition(None, name="idx_created", columns=["created_at"])]
    __table_constraints__ = [
        TableConstraint(None, branch=TableUniqueConstraint(None, ["created_at"]), name="uq_created")
    ]

    @classmethod
    def table_partition(cls):
        return PartitionClause(None, "HASH", keys=[Column(None, "id")])

    created_at: str = ""
    id: Optional[int] = None


class _ChangeDialect(DummyDialect):
    """A real planning dialect that answers three change protocols."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.calls = []

    def _answer(self, label, point):
        self.calls.append(label)
        value = self.answers.get(label)
        if isinstance(value, tuple):
            return dataclasses.replace(point, operations=value)
        return value

    def suggest_column_reorder(self, point):
        return self._answer("column_reorder", point)

    def suggest_table_constraint_change(self, point):
        return self._answer("table_constraint_change", point)

    def suggest_table_index_change(self, point):
        return self._answer("table_index_change", point)


class _ChangeDialectWithAnswers(_ChangeDialect):
    """A planning dialect that answers three points itself; Dummy answers the fourth."""


class _SwitchDialect(DummyDialect):
    """Classifies an unpaired switch-out in its own (fake) vocabulary.

    A real backend answers from its own statement classes; this double answers
    from the statements' ``kind`` marker. The point of the test is that the
    context asks the dialect instead of reading SQL text.
    """

    def change_chain_refusals(self, statements, *, authorized_destructive=False):
        if authorized_destructive:
            return []
        outs = sum(1 for s in statements if getattr(s, "kind", None) == "out")
        ins = sum(1 for s in statements if getattr(s, "kind", None) == "in")
        if outs > ins:
            return ["refused data-moving SWITCH ... TO without a matching switch back"]
        return super().change_chain_refusals(statements)


class _Backend:
    def __init__(self, dialect=None):
        self.dialect = dialect
        self.executed = []

    def execute(self, sql, params=None, options=None):
        self.executed.append(sql)


class _AsyncBackend(_Backend):
    async def execute(self, sql, params=None, options=None):
        self.executed.append(sql)


class _PartitionDialect:
    """Implements the maintenance protocol and reports a chosen capability."""

    def __init__(self, capability, operations=None, refused=False):
        self.capability = capability
        self.operations = operations
        self.refused = refused
        self.calls = []

    def supports_automatic_partitioning(self):
        return self.capability is PartitionCapability.AUTOMATIC

    def supports_table_partitioning(self):
        return self.capability is PartitionCapability.NATIVE

    def suggest_partition_add(self, request):
        self.calls.append(request)
        if self.refused:
            return PartitionAddSuggestion(
                status=SuggestionAnswerStatus.REFUSED, state=SuggestionValueState.ABSENT, alternatives=(PartitionOperation.EXCHANGE,)
            )
        if self.operations:
            return PartitionAddSuggestion(status=SuggestionAnswerStatus.SATISFIED, state=SuggestionValueState.VALUED, operations=self.operations)
        return PartitionAddSuggestion(status=SuggestionAnswerStatus.SATISFIED, state=SuggestionValueState.ABSENT)


# -- Schema outcome ----------------------------------------------------------


def _mixed_outcome():
    """One point of each classification, in plan order."""
    expr = _Expr("REORDER")
    dialect = _ChangeDialectWithAnswers(
        {
            "column_reorder": (expr,),
            "table_constraint_change": False,
            "table_index_change": None,
        }
    )
    ctx = MigrationContext(_Backend(dialect))
    return ctx.plan_schema_change(_Base, _Changed), expr


def test_schema_outcome_classifies_the_answer_states():
    outcome, expr = _mixed_outcome()

    assert outcome.statements == (expr,)
    assert [e.point.label for e in outcome.supported] == ["column_reorder"]
    assert [e.point.label for e in outcome.unsupported] == ["table_constraint_change"]
    assert [e.point.label for e in outcome.no_answer] == [
        "table_index_change",
        "partition_scheme_change",
    ]
    assert outcome.missing == ()
    assert outcome.is_complete is False


def test_schema_outcome_report_names_reasons_without_sql():
    outcome, _ = _mixed_outcome()
    report = outcome.report()

    assert "1 executable statement(s)" in report
    assert "supported: 1 suggestion point(s)" in report
    assert "unsupported: table_constraint_change" in report
    assert "explicitly reported it cannot address the change" in report
    assert "no answer: table_index_change" in report
    assert "no answer: partition_scheme_change" in report
    assert "missing protocol:" not in report
    assert "REORDER" not in report


def test_schema_outcome_report_lists_supported_points():
    dialect = _ChangeDialectWithAnswers(
        {
            "column_reorder": (_Expr("R"),),
            "table_constraint_change": (_Expr("C"),),
            "table_index_change": (_Expr("I"),),
        }
    )
    outcome = MigrationContext(_Backend(dialect)).plan_schema_change(_Base, _Changed)
    assert len(outcome.supported) == 3
    assert "column_reorder via ColumnReorderSuggestionSupport" in outcome.report()
    assert "REORDER" not in outcome.report() and "\nR" not in outcome.report()


# -- Partition outcome -------------------------------------------------------


@pytest.mark.parametrize(
    ("capability", "fragment"),
    [
        (PartitionCapability.AUTOMATIC, "engine manages partitioning itself"),
        (PartitionCapability.UNSUPPORTED, "has no table partitioning"),
    ],
)
def test_unaddressable_capabilities_never_call_a_suggestion(capability, fragment):
    dialect = _PartitionDialect(capability, operations=(_Expr("FABRICATED"),))
    ctx = MigrationContext(_Backend(dialect))
    request = request_for("add", PartitionStrategy.RANGE)

    outcome = ctx.plan_partition_change("add", request)

    assert outcome.capability is capability
    assert outcome.applicable is False
    assert outcome.implemented is False
    assert outcome.operations == ()
    assert outcome.status == "not-applicable"
    assert outcome.state is None
    assert outcome.is_actionable is False
    assert outcome.is_complete is False
    assert dialect.calls == []
    assert "not-applicable" in outcome.report()
    assert fragment in outcome.report()
    assert ctx.apply_change(outcome, allow_incomplete=True) == 0


def test_native_capability_returns_operations_and_applies():
    expr = _Expr("ADD PARTITION")
    dialect = _PartitionDialect(PartitionCapability.NATIVE, operations=(expr,))
    backend = _Backend(dialect)
    ctx = MigrationContext(backend)
    request = request_for("add", PartitionStrategy.RANGE)

    outcome = ctx.plan_partition_change("add", request)

    assert outcome.capability is PartitionCapability.NATIVE
    assert outcome.applicable is True
    assert outcome.implemented is True
    assert outcome.status == "satisfied"
    assert outcome.state == "valued"
    assert outcome.operations == (expr,)
    assert outcome.is_actionable is True
    assert outcome.is_complete is True
    assert dialect.calls == [request]
    assert ctx.apply_change(outcome) == 1
    assert backend.executed == ["ADD PARTITION"]
    assert "1 operation(s) ready to apply" in outcome.report()


def test_native_answer_states_are_preserved():
    expr = _Expr("ADD")
    cases = [
        (dict(operations=(expr,)), "satisfied", "valued", (expr,), True),
        (dict(), "satisfied", "absent", (), True),
        (dict(refused=True), "refused", "absent", (), False),
    ]
    for kwargs, status, state, operations, complete in cases:
        dialect = _PartitionDialect(PartitionCapability.NATIVE, **kwargs)
        outcome = MigrationContext(_Backend(dialect)).plan_partition_change(
            "add", request_for("add", PartitionStrategy.RANGE)
        )
        assert outcome.status == status
        assert outcome.state == state
        assert outcome.operations == operations
        assert outcome.is_complete is complete


def test_native_without_protocol_is_not_implemented():
    class _NoProtocol:
        def supports_table_partitioning(self):
            return True

    ctx = MigrationContext(_Backend(_NoProtocol()))
    outcome = ctx.plan_partition_change("add", request_for("add", PartitionStrategy.RANGE))
    assert outcome.applicable is True
    assert outcome.implemented is False
    assert outcome.status == "not-implemented"
    assert outcome.operations == ()
    assert "does not implement" in outcome.report()


def test_unknown_operation_is_rejected():
    ctx = MigrationContext(_Backend(_PartitionDialect(PartitionCapability.NATIVE)))
    with pytest.raises(ValueError):
        ctx.plan_partition_change("bogus", request_for("add", PartitionStrategy.RANGE))


def test_operation_must_match_the_request():
    ctx = MigrationContext(_Backend(_PartitionDialect(PartitionCapability.NATIVE)))
    with pytest.raises(ValueError, match="does not match"):
        ctx.plan_partition_change(PartitionOperation.DROP, request_for("add", PartitionStrategy.RANGE))


# -- apply_change guard ------------------------------------------------------


def test_incomplete_outcome_is_refused_unless_allowed():
    outcome, expr = _mixed_outcome()
    backend = _Backend()
    ctx = MigrationContext(backend, dry_run=True)

    with pytest.raises(ValueError, match="allow_incomplete") as excinfo:
        ctx.apply_change(outcome)
    assert "unsupported: table_constraint_change" in str(excinfo.value)
    assert ctx.dry_run_sql == []

    assert ctx.apply_change(outcome, allow_incomplete=True) == 1
    assert ctx.dry_run_sql == [(expr.sql, ())]
    assert backend.executed == []


def _destructive_outcome(expr):
    return SchemaChangeOutcome(statements=(expr,))


@pytest.mark.parametrize(
    ("expr", "label"),
    [
        (
            DropTableStatement(DummyDialect(), Table(DummyDialect(), "events")),
            "DropTableStatement",
        ),
        (TruncateStatement(DummyDialect(), Table(DummyDialect(), "events")), "TruncateStatement"),
        (DeleteStatement(DummyDialect(), Table(DummyDialect(), "events")), "DeleteStatement"),
        (DropSchemaStatement(DummyDialect(), Schema(DummyDialect(), "app")), "DropSchemaStatement"),
    ],
)
def test_destructive_statements_are_refused_unless_authorized(expr, label):
    backend = _Backend()
    ctx = MigrationContext(backend)
    outcome = _destructive_outcome(expr)

    with pytest.raises(ValueError, match="refused destructive DDL") as excinfo:
        ctx.apply_change(outcome)
    assert label in str(excinfo.value)
    assert backend.executed == []

    assert ctx.apply_change(outcome, authorized_destructive=True) == 1
    assert len(backend.executed) == 1


def test_multi_action_statement_is_always_refused():
    expr = _MultiActionStatement(_Expr("A"), _Expr("B"))
    outcome = _destructive_outcome(expr)
    ctx = MigrationContext(_Backend())

    with pytest.raises(ValueError, match="one expression must map to exactly one action"):
        ctx.apply_change(outcome)
    with pytest.raises(ValueError, match="one expression must map to exactly one action"):
        ctx.apply_change(outcome, authorized_destructive=True)


def test_unbalanced_switch_is_refused_but_a_round_trip_is_allowed():
    """The backend classifies data-moving statements in its own vocabulary.

    The context never reads SQL text: it asks the dialect ``change_chain_refusals``,
    which here recognises the fake statements' own ``kind`` marker. A real backend
    (SQL Server) answers from its ``SWITCH PARTITION`` classes the same way.
    """
    switch_out = _Expr("out", kind="out")
    switch_back = _Expr("in", kind="in")
    backend = _Backend(_SwitchDialect())
    ctx = MigrationContext(backend)

    with pytest.raises(ValueError, match="SWITCH"):
        ctx.apply_change(_destructive_outcome(switch_out))
    assert backend.executed == []

    assert ctx.apply_change(SchemaChangeOutcome(statements=(switch_out, switch_back))) == 2
    assert backend.executed == [switch_out.sql, switch_back.sql]


# -- Sync / async parity -----------------------------------------------------


def test_builtin_dialects_answer_the_scheme_change_point():
    """SQLite and Dummy no longer leave the fourth change point as missing."""
    point = PartitionSchemeChangeSuggestion()

    sqlite = SQLiteDialect()
    assert isinstance(sqlite, PartitionSchemeChangeSuggestionSupport)
    assert sqlite.suggest_partition_scheme_change(point).operations is False

    dummy = DummyDialect()
    assert isinstance(dummy, PartitionSchemeChangeSuggestionSupport)
    assert dummy.suggest_partition_scheme_change(point).operations is None


def test_sync_context_applies_only_the_outcome_chain():
    expr = _Expr("R")
    dialect = _ChangeDialectWithAnswers({"column_reorder": (expr,)})
    backend = _Backend(dialect)
    ctx = MigrationContext(backend)

    outcome = ctx.plan_schema_change(_Base, _Changed)
    assert ctx.apply_change(outcome, allow_incomplete=True) == 1
    assert backend.executed == [expr.sql]


@pytest.mark.asyncio
async def test_async_context_matches_sync_planning_and_application():
    expr = _Expr("R")
    dialect = _ChangeDialectWithAnswers({"column_reorder": (expr,)})
    backend = _AsyncBackend(dialect)
    ctx = AsyncMigrationContext(backend)

    outcome = ctx.plan_schema_change(_Base, _Changed)
    assert outcome.missing == ()
    assert [e.point.label for e in outcome.no_answer] == [
        "table_constraint_change",
        "table_index_change",
        "partition_scheme_change",
    ]
    assert await ctx.apply_change(outcome, allow_incomplete=True) == 1
    assert backend.executed == [expr.sql]

    partition = _PartitionDialect(PartitionCapability.AUTOMATIC, operations=(_Expr("X"),))
    pctx = AsyncMigrationContext(_AsyncBackend(partition))
    poutcome = pctx.plan_partition_change("add", request_for("add", PartitionStrategy.RANGE))
    assert poutcome.operations == ()
    assert poutcome.status == "not-applicable"
    assert partition.calls == []
    assert await pctx.apply_change(poutcome, allow_incomplete=True) == 0


@pytest.mark.asyncio
async def test_async_guard_refuses_the_same_destructive_statement():
    ctx = AsyncMigrationContext(_AsyncBackend())
    expr = DeleteStatement(DummyDialect(), Table(DummyDialect(), "events"))
    with pytest.raises(ValueError, match="refused destructive DDL"):
        await ctx.apply_change(_destructive_outcome(expr))


def test_outcome_types_are_frozen():
    outcome = SchemaChangeOutcome()
    with pytest.raises(dataclasses.FrozenInstanceError):
        outcome.statements = ()

    partition = PartitionChangeOutcome(
        capability=PartitionCapability.NATIVE,
        operation=PartitionOperation.ADD,
        applicable=True,
        implemented=True,
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        partition.operations = ()


def test_partition_capability_has_no_dialect_method():
    """The three-way answer is derived from probes, not read from a method."""
    dialect = _PartitionDialect(PartitionCapability.AUTOMATIC)
    assert not hasattr(dialect, "partition_capability")
    assert dialect.supports_automatic_partitioning() is True
    assert dialect.supports_table_partitioning() is False
