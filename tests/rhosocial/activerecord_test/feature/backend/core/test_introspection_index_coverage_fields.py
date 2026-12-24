# tests/rhosocial/activerecord_test/feature/backend/core/test_introspection_index_coverage_fields.py
"""The coverage-shaped introspection fields: optional, defaulted, inert.

These fields widen core metadata so a static analysis can read a prefix key,
an expression key, an INCLUDE column or a hidden index.  Every one has a default
that preserves the old constructor, because a backend fills them later.
"""

from rhosocial.activerecord.backend.introspection.types import (
    IndexColumnInfo,
    IndexInfo,
)


class TestIndexColumnInfoDefaults:
    def test_a_plain_column_needs_only_a_name(self):
        entry = IndexColumnInfo("status")
        assert entry.prefix_length is None
        assert entry.expression is None
        assert entry.is_included is False

    def test_old_positional_arguments_still_work(self):
        entry = IndexColumnInfo("status", 1, True, False)
        assert entry.ordinal_position == 1
        assert entry.is_descending is True
        assert entry.is_nulls_first is False
        assert entry.prefix_length is None
        assert entry.is_included is False

    def test_a_prefix_key_records_its_length(self):
        entry = IndexColumnInfo("name", prefix_length=12)
        assert entry.prefix_length == 12
        assert entry.expression is None

    def test_an_expression_key_records_the_expression(self):
        entry = IndexColumnInfo("lower_email", expression="lower(email)")
        assert entry.expression == "lower(email)"
        assert entry.prefix_length is None

    def test_an_include_column_is_marked(self):
        entry = IndexColumnInfo("status", is_included=True)
        assert entry.is_included is True


class TestIndexInfoDefaults:
    def test_an_index_is_visible_by_default(self):
        index = IndexInfo(name="idx_status", table_name="items")
        assert index.is_visible is True
        assert index.columns == []

    def test_a_hidden_index_records_visibility(self):
        index = IndexInfo(name="idx_status", table_name="items", is_visible=False)
        assert index.is_visible is False

    def test_coverage_fields_do_not_disturb_existing_equality(self):
        left = IndexInfo(
            name="idx_status",
            table_name="items",
            columns=[IndexColumnInfo("status")],
        )
        right = IndexInfo(
            name="idx_status",
            table_name="items",
            columns=[IndexColumnInfo("status", is_included=False)],
        )
        assert left == right

    def test_the_new_fields_participate_in_equality(self):
        left = IndexInfo(
            name="idx_status",
            table_name="items",
            columns=[IndexColumnInfo("name", prefix_length=8)],
        )
        right = IndexInfo(
            name="idx_status",
            table_name="items",
            columns=[IndexColumnInfo("name")],
        )
        assert left != right

        visible = IndexInfo(name="idx", table_name="items")
        hidden = IndexInfo(name="idx", table_name="items", is_visible=False)
        assert visible != hidden
