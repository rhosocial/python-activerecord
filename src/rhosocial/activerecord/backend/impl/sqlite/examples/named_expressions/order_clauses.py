# src/rhosocial/activerecord/backend/impl/sqlite/examples/named_expressions/order_clauses.py
"""
Clause named expression examples — WHERE / JOIN / GROUP BY / ORDER BY / LIMIT.

Each function takes 'dialect' as first parameter and returns
a BaseExpression that demonstrates a specific SQL clause.

These are constructing-block examples that show how individual clauses
compose into complete queries.
"""

from rhosocial.activerecord.backend.expression import (
    QueryStatement,
    Column,
    ComparisonPredicate,
    Parameter,
    functions,
    WhereClause,
    JoinClause,
    GroupByHavingClause,
    OrderByClause,
    LimitOffsetClause,
    SelectModifier,
)
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from .....expression.objects import Table
from ..defaults import DEFAULT_ORDER_STATUS


def where_example(dialect, status: str = "active"):
    """SELECT with WHERE filter.

    Demonstrates the WhereClause constructing block.

    Args:
        dialect: SQL dialect instance.
        status: Status value to filter by.

    Returns:
        QueryStatement with WHERE clause.
    """
    return QueryStatement(
        dialect,
        select=[Column(dialect, "id"), Column(dialect, "status")],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        where=WhereClause(
            dialect,
            condition=ComparisonPredicate(dialect, "=", Column(dialect, "status"), Parameter(dialect, status)),
        ),
    )


def join_example(dialect, user_id: int = 1):
    """SELECT with JOIN.

    Demonstrates JoinClause and JoinType constructing blocks.

    Args:
        dialect: SQL dialect instance.
        user_id: User identifier.

    Returns:
        QueryStatement with JOIN.
    """
    return QueryStatement(
        dialect,
        select=[
            Column(dialect, "o.id"),
            Column(dialect, "o.status"),
            Column(dialect, "u.name"),
        ],
        from_=JoinClause(
            dialect,
            left_table=NamedRelationRef(dialect, Table(dialect, "orders"), alias="o"),
            right_table=NamedRelationRef(dialect, Table(dialect, "users"), alias="u"),
            join_type="INNER JOIN",
            condition=ComparisonPredicate(dialect, "=", Column(dialect, "o.user_id"), Column(dialect, "u.id")),
        ),
        where=WhereClause(
            dialect,
            condition=ComparisonPredicate(dialect, "=", Column(dialect, "u.id"), Parameter(dialect, user_id)),
        ),
    )


def group_by_example(dialect, min_total: float = 100.0):
    """SELECT with GROUP BY and HAVING.

    Demonstrates GroupByHavingClause constructing block.

    Args:
        dialect: SQL dialect instance.
        min_total: Minimum total for HAVING filter.

    Returns:
        QueryStatement with GROUP BY / HAVING.
    """
    return QueryStatement(
        dialect,
        select=[
            Column(dialect, "status"),
            functions.count(dialect, Column(dialect, "id")).as_("cnt"),
        ],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        group_by_having=GroupByHavingClause(
            dialect,
            group_by=[Column(dialect, "status")],
        ),
    )


def order_by_example(dialect, limit: int = 10):
    """SELECT with ORDER BY and LIMIT.

    Demonstrates OrderByClause and LimitOffsetClause.

    Args:
        dialect: SQL dialect instance.
        limit: Maximum number of rows.

    Returns:
        QueryStatement with ORDER BY and LIMIT.
    """
    return QueryStatement(
        dialect,
        select=[Column(dialect, "id"), Column(dialect, "status"), Column(dialect, "amount")],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        order_by=OrderByClause(
            dialect,
            expressions=[(Column(dialect, "amount"), "DESC")],
        ),
        limit_offset=LimitOffsetClause(
            dialect,
            limit=limit,
        ),
    )


def distinct_example(dialect):
    """SELECT DISTINCT.

    Demonstrates the SelectModifier constructing block.

    Args:
        dialect: SQL dialect instance.

    Returns:
        QueryStatement with DISTINCT modifier.
    """
    return QueryStatement(
        dialect,
        select=[Column(dialect, "status")],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        select_modifier=SelectModifier.DISTINCT,
    )


def compound_example(dialect, user_id: int = 1, status: str = DEFAULT_ORDER_STATUS):
    """Combined clauses — WHERE + JOIN + ORDER BY + LIMIT.

    Demonstrates how multiple clauses compose together.

    Args:
        dialect: SQL dialect instance.
        user_id: User identifier.
        status: Status filter.

    Returns:
        QueryStatement with multiple clauses.
    """
    return QueryStatement(
        dialect,
        select=[
            Column(dialect, "o.id"),
            Column(dialect, "o.status"),
            Column(dialect, "o.amount"),
            Column(dialect, "u.name"),
        ],
        from_=JoinClause(
            dialect,
            left_table=NamedRelationRef(dialect, Table(dialect, "orders"), alias="o"),
            right_table=NamedRelationRef(dialect, Table(dialect, "users"), alias="u"),
            join_type="INNER JOIN",
            condition=ComparisonPredicate(dialect, "=", Column(dialect, "o.user_id"), Column(dialect, "u.id")),
        ),
        where=WhereClause(
            dialect,
            condition=(
                (ComparisonPredicate(dialect, "=", Column(dialect, "o.user_id"), Parameter(dialect, user_id)))
                & (ComparisonPredicate(dialect, "=", Column(dialect, "o.status"), Parameter(dialect, status)))
            ),
        ),
        order_by=OrderByClause(
            dialect,
            expressions=[(Column(dialect, "o.id"), "DESC")],
        ),
        limit_offset=LimitOffsetClause(
            dialect,
            limit=5,
        ),
    )
