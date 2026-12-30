# tests/rhosocial/activerecord_test/feature/backend/dummy/statements/test_statements_partition_selection.py
"""Tests for explicit partition selection on DQL/DML statements.

The generic renderer is exercised on a local dialect that composes the
partition-selection mixin with the dummy dialect; the dummy dialect alone has
no partition vocabulary, which is what the refusal tests use.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    DeleteStatement,
    InsertStatement,
    MergeStatement,
    NumericColumn,
    Parameter,
    QueryStatement,
    UpdateStatement,
    ValuesSource,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts import PartitionSelection
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect


class _PartitionDialect(DummyDialect):
    """A dummy dialect that can spell every statement form."""

    def supports_partition_selection_select(self) -> bool:
        return True

    def supports_partition_selection_insert(self) -> bool:
        return True

    def supports_partition_selection_update(self) -> bool:
        return True

    def supports_partition_selection_delete(self) -> bool:
        return True


class _MergeDialect(DummyDialect):
    """A dummy dialect that spells MERGE but not partition selection in it."""

    def supports_merge_statement(self) -> bool:
        return True


class _MergePartitionDialect(_MergeDialect):
    """A dummy dialect that spells MERGE with a partition selection."""

    def supports_partition_selection_merge(self) -> bool:
        return True


class TestPartitionSelectionShape:
    """The node accepts exactly one well-formed target form."""

    def test_requires_a_target(self, dummy_dialect: DummyDialect):
        with pytest.raises(ValueError, match="exactly one of names or for_key"):
            PartitionSelection(dummy_dialect)

    def test_rejects_both_targets(self, dummy_dialect: DummyDialect):
        with pytest.raises(ValueError, match="exactly one of names or for_key"):
            PartitionSelection(
                dummy_dialect,
                names=("p0",),
                for_key=(Parameter(dummy_dialect, 1),),
            )

    def test_rejects_non_string_name(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match=r"names\[0\] must be a str"):
            PartitionSelection(dummy_dialect, names=(1,))

    def test_rejects_empty_name(self, dummy_dialect: DummyDialect):
        with pytest.raises(ValueError, match=r"names\[0\] is empty"):
            PartitionSelection(dummy_dialect, names=("",))

    def test_rejects_non_expression_key(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match=r"for_key\[0\] must be a BaseExpression"):
            PartitionSelection(dummy_dialect, for_key=("x",))

    def test_rejects_non_bool_subpartition(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="subpartition must be a bool"):
            PartitionSelection(dummy_dialect, names=("p0",), subpartition="yes")


class TestGenericPartitionSelectionRendering:
    """One renderer serves SELECT, INSERT, UPDATE and DELETE."""

    @staticmethod
    def _table(dialect: DummyDialect) -> Table:
        return Table(dialect, "orders")

    def test_select_renders_after_relation_before_alias(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, names=("p0", "p1"))
        source = NamedRelationRef(
            dialect, self._table(dialect), partition=selection, alias="o"
        )
        sql, params = QueryStatement(
            dialect, select=[NumericColumn(dialect, "id")], from_=source
        ).to_sql()
        assert sql == 'SELECT "id" FROM "orders" PARTITION ("p0", "p1") AS "o"'
        assert params == ()

    def test_insert_renders_after_target_table(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, names=("p0",))
        sql, params = InsertStatement(
            dialect,
            into=self._table(dialect),
            source=ValuesSource(dialect, values_list=[[Parameter(dialect, 1)]]),
            columns=["payload"],
            partition=selection,
        ).to_sql()
        assert sql == 'INSERT INTO "orders" PARTITION ("p0") ("payload") VALUES (?)'
        assert params == (1,)

    def test_update_renders_after_target_table(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, names=("p0",))
        sql, params = UpdateStatement(
            dialect,
            table=self._table(dialect),
            assignments={"payload": Parameter(dialect, "x")},
            where=NumericColumn(dialect, "id") == Parameter(dialect, 1),
            partition=selection,
        ).to_sql()
        assert (
            sql == 'UPDATE "orders" PARTITION ("p0") SET "payload" = ? WHERE "id" = ?'
        )
        assert params == ("x", 1)

    def test_delete_renders_after_target_table(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, names=("p0",))
        sql, params = DeleteStatement(
            dialect,
            tables=self._table(dialect),
            where=NumericColumn(dialect, "id") == Parameter(dialect, 1),
            partition=selection,
        ).to_sql()
        assert sql == 'DELETE FROM "orders" PARTITION ("p0") WHERE "id" = ?'
        assert params == (1,)

    def test_subpartition_requires_the_switch(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, names=("sp0",), subpartition=True)
        with pytest.raises(UnsupportedFeatureError, match="SUBPARTITION"):
            DeleteStatement(dialect, tables=self._table(dialect), partition=selection).to_sql()

    def test_for_key_requires_the_switch(self):
        dialect = _PartitionDialect()
        selection = PartitionSelection(dialect, for_key=(Parameter(dialect, 1),))
        with pytest.raises(UnsupportedFeatureError, match="PARTITION FOR"):
            DeleteStatement(dialect, tables=self._table(dialect), partition=selection).to_sql()


class TestPartitionSelectionRefusal:
    """A dialect without the vocabulary refuses instead of dropping the clause."""

    def test_select_without_switch_refuses(self, dummy_dialect: DummyDialect):
        selection = PartitionSelection(dummy_dialect, names=("p0",))
        source = NamedRelationRef(
            dummy_dialect, Table(dummy_dialect, "orders"), partition=selection
        )
        with pytest.raises(UnsupportedFeatureError, match="PARTITION selection in SELECT"):
            QueryStatement(
                dummy_dialect, select=[NumericColumn(dummy_dialect, "id")], from_=source
            ).to_sql()

    def test_insert_without_switch_refuses(self, dummy_dialect: DummyDialect):
        selection = PartitionSelection(dummy_dialect, names=("p0",))
        with pytest.raises(UnsupportedFeatureError, match="PARTITION selection in INSERT"):
            InsertStatement(
                dummy_dialect,
                into=Table(dummy_dialect, "orders"),
                source=ValuesSource(
                    dummy_dialect, values_list=[[Parameter(dummy_dialect, 1)]]
                ),
                partition=selection,
            ).to_sql()

    def test_partition_and_temporal_are_mutually_exclusive(self, dummy_dialect: DummyDialect):
        selection = PartitionSelection(dummy_dialect, names=("p0",))
        with pytest.raises(ValueError, match="temporal clause"):
            NamedRelationRef(
                dummy_dialect,
                Table(dummy_dialect, "orders"),
                temporal_options={"as_of": "2026-01-01"},
                partition=selection,
            )

    def test_partition_must_be_a_selection(self, dummy_dialect: DummyDialect):
        with pytest.raises(TypeError, match="partition must be a PartitionSelection"):
            NamedRelationRef(
                dummy_dialect, Table(dummy_dialect, "orders"), partition="p0"
            )


class TestMergePartitionSelection:
    """MERGE has its own domain gate, like every other statement."""

    def test_merge_renders_partition_after_target(self):
        dialect = _MergePartitionDialect()
        sql, params = MergeStatement(
            dialect,
            target_table=Table(dialect, "orders"),
            source=NamedRelationRef(dialect, Table(dialect, "staging")),
            on_condition=NumericColumn(dialect, "id") == Parameter(dialect, 1),
            partition=PartitionSelection(dialect, names=("p0",)),
        ).to_sql()
        assert sql == 'MERGE INTO "orders" PARTITION ("p0") USING "staging" ON "id" = ?'
        assert params == (1,)

    def test_merge_without_switch_refuses(self):
        dialect = _MergeDialect()
        with pytest.raises(UnsupportedFeatureError, match="PARTITION selection in MERGE"):
            MergeStatement(
            dialect,
            target_table=Table(dialect, "orders"),
            source=NamedRelationRef(dialect, Table(dialect, "staging")),
            on_condition=NumericColumn(dialect, "id") == Parameter(dialect, 1),
            partition=PartitionSelection(dialect, names=("p0",)),
        ).to_sql()