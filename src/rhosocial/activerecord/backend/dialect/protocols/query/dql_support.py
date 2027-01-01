# src/rhosocial/activerecord/backend/dialect/protocols/query/dql_support.py
"""Protocol for base DQL formatting. Pure-format family group (supports empty)."""

from typing import TYPE_CHECKING, Tuple
from typing import runtime_checkable, Protocol

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.query_parts.query_parts import (
        GroupByHavingClause,
        IndexColumn,
        LimitOffsetClause,
        OrderByClause,
        OrderByItem,
        WhereClause,
    )
    from ....expression.statements.dql import QueryStatement


@runtime_checkable
class DQLSupport(Protocol):
    def validate_with_ties_has_limit(self, expr: "LimitOffsetClause") -> bool:
        """One check: WITH TIES carries a row limit. Returns True or raises."""
        ...  # pragma: no cover

    def format_limit_offset_clause(self, expr: "LimitOffsetClause") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def format_where_clause(self, expr: "WhereClause") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def format_order_by_clause(self, expr: "OrderByClause") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def format_order_by_item(self, expr: "OrderByItem") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def format_index_column(self, expr: "IndexColumn") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def format_group_by_having_clause(self, expr: "GroupByHavingClause") -> Tuple[str, tuple]:
        ...  # pragma: no cover

    def supports_having_without_group_by(self) -> bool:
        """Whether a HAVING clause is allowed without a GROUP BY clause.

        SQL engines differ here: some treat the whole result as one implicit
        group, some require GROUP BY, and some gate the form behind a
        version or setting. The dialect answers for the engine it targets.
        """
        ...  # pragma: no cover

    def format_query_statement(self, expr: "QueryStatement") -> Tuple[str, tuple]:
        ...  # pragma: no cover
