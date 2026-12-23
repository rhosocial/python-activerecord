"""
Test for ReturningSupport protocol implementation.

This test creates a dialect that does not support RETURNING clauses and verifies that
the corresponding capability flags work correctly.
"""

import pytest

from rhosocial.activerecord.backend.dialect import (
    SQLDialectBase,
    ReturningSupport,
    UnsupportedFeatureError,
)
from rhosocial.activerecord.backend.dialect.mixins import DMLMixin, ExpressionMixin
from rhosocial.activerecord.backend.expression.objects import Table


class NoReturningDialect(SQLDialectBase, ExpressionMixin, DMLMixin, ReturningSupport):
    """Dialect that does not support RETURNING clauses."""

    def supports_returning_insert(self) -> bool:
        return False

    def supports_returning_update(self) -> bool:
        return False

    def supports_returning_delete(self) -> bool:
        return False


class OnlyInsertReturningDialect(SQLDialectBase, ExpressionMixin, DMLMixin, ReturningSupport):
    """Dialect that only supports RETURNING for INSERT."""

    def supports_returning_insert(self) -> bool:
        return True

    def supports_returning_update(self) -> bool:
        return False

    def supports_returning_delete(self) -> bool:
        return False


def test_no_returning_dialect_does_not_support_features():
    """Test that no-returning dialect properly indicates lack of RETURNING clause features."""
    dialect = NoReturningDialect()

    assert isinstance(dialect, ReturningSupport)
    assert not dialect.supports_returning_insert()
    assert not dialect.supports_returning_update()
    assert not dialect.supports_returning_delete()


def test_dml_specific_returning_support():
    """Test that DML-specific returning support flags work correctly."""
    dialect = OnlyInsertReturningDialect()

    assert isinstance(dialect, ReturningSupport)
    assert dialect.supports_returning_insert()
    assert not dialect.supports_returning_update()
    assert not dialect.supports_returning_delete()


class TestFormatDmlReturningErrors:
    """Test that UnsupportedFeatureError is raised for DML RETURNING when unsupported.

    The relation each statement names is a stub, but it is a stub *of the
    right kind*: ``MagicMock(spec=Table)`` passes the formatter's ``isinstance``
    check while still rendering whatever ``to_sql`` is told to return. An
    unspecced mock is not a Table, so it would be refused for being the wrong
    object kind before the RETURNING check ever ran.
    """

    def test_format_insert_returning_unsupported(self):
        """Test INSERT RETURNING raises error when insert returning is unsupported."""
        from unittest.mock import MagicMock

        dialect = NoReturningDialect()
        dialect.strict_validation = False
        mock_expr = MagicMock()
        mock_expr.into = MagicMock(spec=Table)
        mock_expr.into.to_sql.return_value = ("test_table", ())
        mock_expr.columns = []
        mock_expr.source.to_sql.return_value = ("", ())
        mock_expr.on_conflict = None
        mock_expr.returning = MagicMock()
        mock_expr.partition = None

        with pytest.raises(UnsupportedFeatureError, match="RETURNING clause in INSERT"):
            dialect.format_insert_statement(mock_expr)

    def test_format_update_returning_unsupported(self):
        """Test UPDATE RETURNING raises error when update returning is unsupported."""
        from unittest.mock import MagicMock

        dialect = NoReturningDialect()
        mock_expr = MagicMock()
        mock_expr.table = MagicMock(spec=Table)
        mock_expr.table.to_sql.return_value = ("test_table", ())
        mock_expr.assignments = {}
        mock_expr.from_ = None
        mock_expr.where = None
        mock_expr.returning = MagicMock()
        mock_expr.partition = None

        with pytest.raises(UnsupportedFeatureError, match="RETURNING clause in UPDATE"):
            dialect.format_update_statement(mock_expr)

    def test_format_delete_returning_unsupported(self):
        """Test DELETE RETURNING raises error when delete returning is unsupported."""
        from unittest.mock import MagicMock

        dialect = NoReturningDialect()
        dialect.strict_validation = False
        mock_table = MagicMock(spec=Table)
        mock_table.to_sql.return_value = ("test_table", ())
        mock_expr = MagicMock()
        mock_expr.tables = [mock_table]
        mock_expr.using = None
        mock_expr.where = None
        mock_expr.returning = MagicMock()
        mock_expr.partition = None

        with pytest.raises(UnsupportedFeatureError, match="RETURNING clause in DELETE"):
            dialect.format_delete_statement(mock_expr)
