# src/rhosocial/activerecord/backend/expression/value_types/proposed.py
"""The value an INSERT proposes for a column.

A conflict clause that writes a column back needs the incoming row's value,
not the stored one. The spelling differs per engine -- PostgreSQL and SQLite
name the pseudo-relation ``excluded``, MySQL and MariaDB use ``VALUES(col)`` --
so the node states *which column*s proposed value is meant and the dialect
formats it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..bases.bases import BaseExpression

if TYPE_CHECKING:  # pragma: no cover
    from ..dialect.base import SQLDialectBase


class ProposedValue(BaseExpression):
    """The value the INSERT proposes for ``column``.

    The column is named, not quoted: the dialect owns the spelling of the
    pseudo-relation and of the identifier.
    """

    def __init__(self, dialect: "SQLDialectBase", column: str):
        super().__init__(dialect)
        if not isinstance(column, str) or not column:
            raise TypeError("column must be a non-empty column name")
        self.column = column

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_proposed_value"


__all__ = ["ProposedValue"]
