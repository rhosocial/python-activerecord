# tests/rhosocial/activerecord_test/feature/backend/sqlite/introspection/test_intro_index_parsing_unit.py
"""Pure unit tests for SQLite's index pragma parsing.

No database is opened: the inputs are the synthetic ``PRAGMA index_list`` /
``PRAGMA index_xinfo`` rows SQLite emits, in the shape the pragmas return them.
The parser reductions are pure, so they are called directly.

The facts pinned here are the ones a plan or a coverage analysis later depends
on: partiality comes from ``index_list.partial`` (not from a nameless payload
row), an expression key is marked as one, and a ``WITHOUT ROWID`` primary-key
b-tree's payload columns are included rather than key entries.
"""

from rhosocial.activerecord.backend.impl.sqlite.introspection.introspector import (
    SQLiteIntrospectorMixin,
)
from rhosocial.activerecord.backend.introspection.types import IndexInfo


def _xinfo(seqno, cid, name, key=1, desc=0):
    return {
        "seqno": seqno,
        "cid": cid,
        "name": name,
        "desc": desc,
        "coll": "BINARY",
        "key": key,
    }


def _index_list(name="idx_a", unique=0, origin="c", partial=0):
    return {
        "seq": 0,
        "name": name,
        "unique": unique,
        "origin": origin,
        "partial": partial,
    }


def _parse(index_row, xinfo_rows, filter_condition=None) -> IndexInfo:
    return SQLiteIntrospectorMixin.parse_index_info(
        index_row, xinfo_rows, "t", "main", filter_condition
    )


class TestIndexPartiality:
    """``index_list.partial`` decides partiality, not the payload row shape."""

    def test_trailing_rowid_row_does_not_make_an_index_partial(self):
        # Every ordinary index ends with this nameless key=0 row.
        info = _parse(
            _index_list(partial=0),
            [_xinfo(0, 1, "a"), _xinfo(1, -1, None, key=0)],
        )
        assert info.filter_condition is None
        assert [column.name for column in info.columns] == ["a"]

    def test_a_partial_index_keeps_its_predicate(self):
        info = _parse(
            _index_list(name="idx_part", partial=1),
            [_xinfo(0, 3, "c"), _xinfo(1, -1, None, key=0)],
            filter_condition="c > 0",
        )
        assert info.filter_condition == "c > 0"

    def test_filter_condition_parser_reads_the_where_clause(self):
        ddl = "CREATE INDEX idx_part ON t(c) WHERE c > 0;"
        assert SQLiteIntrospectorMixin.parse_index_filter_condition(ddl) == "c > 0"

    def test_filter_condition_parser_answers_none_without_a_where_clause(self):
        ddl = "CREATE INDEX idx_a ON t(a);"
        assert SQLiteIntrospectorMixin.parse_index_filter_condition(ddl) is None
        assert SQLiteIntrospectorMixin.parse_index_filter_condition(None) is None


class TestIndexColumnShapes:
    """``index_xinfo`` rows become column entries with their real shape."""

    def test_expression_key_is_marked_without_inventing_its_text(self):
        info = _parse(
            _index_list(name="idx_expr"),
            [_xinfo(0, -2, None, key=1), _xinfo(1, -1, None, key=0)],
        )
        assert len(info.columns) == 1
        column = info.columns[0]
        # Neither the name nor the expression text is in the pragma.
        assert column.name == ""
        assert column.expression == ""
        assert column.is_descending is False
        assert column.is_included is False

    def test_without_rowid_payload_columns_are_included(self):
        info = _parse(
            _index_list(name="sqlite_autoindex_w_1", unique=1, origin="pk"),
            [
                _xinfo(0, 0, "a", key=1),
                _xinfo(1, 1, "b", key=0),
                _xinfo(2, 2, "c", key=0),
            ],
        )
        assert [(column.name, column.is_included) for column in info.columns] == [
            ("a", False),
            ("b", True),
            ("c", True),
        ]
        assert [column.ordinal_position for column in info.columns] == [1, 2, 3]

    def test_key_order_and_descending_come_from_the_pragma(self):
        info = _parse(
            _index_list(name="idx_mixed"),
            [
                _xinfo(0, 1, "a"),
                _xinfo(1, -2, None, desc=1),
                _xinfo(2, -1, None, key=0),
            ],
        )
        assert [column.ordinal_position for column in info.columns] == [1, 2]
        assert info.columns[0].is_descending is False
        assert info.columns[1].is_descending is True

    def test_nameless_rowid_entry_is_not_reported(self):
        info = _parse(
            _index_list(),
            [_xinfo(0, 1, "a"), _xinfo(1, -1, None, key=0)],
        )
        assert all(column.name for column in info.columns)


class TestIndexFlags:
    """The flags ``list_indexes`` already exposed are preserved."""

    def test_primary_key_origin(self):
        info = _parse(
            _index_list(name="sqlite_autoindex_t_1", unique=1, origin="pk"),
            [_xinfo(0, 0, "id")],
        )
        assert info.is_primary is True
        assert info.is_unique is True
        assert info.extra == {"origin": "pk"}

    def test_unique_origin(self):
        info = _parse(
            _index_list(name="idx_u", unique=1, origin="u"),
            [_xinfo(0, 1, "a")],
        )
        assert info.is_unique is True
        assert info.is_primary is False
        assert info.extra == {"origin": "u"}

    def test_plain_create_index_is_not_unique_or_primary(self):
        info = _parse(_index_list(), [_xinfo(0, 1, "a")])
        assert info.is_unique is False
        assert info.is_primary is False
        assert info.name == "idx_a"
        assert info.table_name == "t"
        assert info.schema == "main"
