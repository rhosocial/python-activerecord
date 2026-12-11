from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.expression.predicates.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.statements.explain import ExplainType, ExplainOptions
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    ColumnConstraint,
)
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    InsertStatement,
    ValuesSource,
    QueryStatement,
    ExplainStatement,
    CreateIndexStatement,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend

"""
EXPLAIN and Query Plan analysis - SQLite.

This example demonstrates:
1. Using EXPLAIN QUERY PLAN to analyze query execution
2. Understanding scan types (SCAN vs SEARCH)
3. Index usage analysis
4. Interpreting query plan output
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================


config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
dialect = backend.dialect

create_table = CreateTableStatement(
    dialect=dialect,
    table_name="users",
    columns=[
        ColumnDefinition(
            dialect,
            "id"[0],
            TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType())[0],
            constraints=[
                ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
            ],
            attributes=TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType())[
                1
            ],
        ),
        ColumnDefinition(
            dialect,
            "name",
            TextType(),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
            ],
        ),
        ColumnDefinition(dialect, "email", TextType()),
    ],
    if_not_exists=True,
)
sql, params = create_table.to_sql()
backend.execute(sql, params)

create_index = CreateIndexStatement(
    dialect=dialect,
    index_name="idx_users_email",
    table_name="users",
    columns=["email"],
    if_not_exists=True,
)
sql, params = create_index.to_sql()
backend.execute(sql, params)

users = [
    ("Alice", "alice@example.com"),
    ("Bob", "bob@example.com"),
    ("Charlie", "charlie@example.com"),
]
for name, email in users:
    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "users"),
        columns=["name", "email"],
        source=ValuesSource(dialect, [[Parameter(dialect, name), Parameter(dialect, email)]]),
    )
    sql, params = insert_expr.to_sql()
    backend.execute(sql, params)

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# 1. EXPLAIN QUERY PLAN for table scan (no index on name column)
query1 = QueryStatement(
    dialect=dialect,
    select=[Column(dialect, "*")],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=ComparisonPredicate(
        "=",
        Column(dialect, "name"),
        Parameter(dialect, "Alice"),
    ),
)
explain_scan = ExplainStatement(
    dialect=dialect,
    statement=query1,
    options=ExplainOptions(type=ExplainType.QUERY_PLAN),
)
sql, params = explain_scan.to_sql()
print("1. Table SCAN (no index on name):")
print(f"SQL: {sql}")
result = backend.execute(sql, params)
for row in result.data:
    print(f"  {row}")

# 2. EXPLAIN QUERY PLAN for index search (email has index)
query2 = QueryStatement(
    dialect=dialect,
    select=[Column(dialect, "*")],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=ComparisonPredicate(
        "=",
        Column(dialect, "email"),
        Parameter(dialect, "alice@example.com"),
    ),
)
explain_search = ExplainStatement(
    dialect=dialect,
    statement=query2,
    options=ExplainOptions(type=ExplainType.QUERY_PLAN),
)
sql, params = explain_search.to_sql()
print("\n2. Index SEARCH (using idx_users_email):")
print(f"SQL: {sql}")
result = backend.execute(sql, params)
for row in result.data:
    print(f"  {row}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
backend.disconnect()

# ============================================================
# SECTION: Summary
# ============================================================
# Key points:
# 1. Use ExplainType.QUERY_PLAN for SQLite query plan analysis
# 2. "SCAN" = full table scan, "SEARCH" = index used
# 3. "USING INDEX" shows which index is being used
# 4. Query plan helps identify performance bottlenecks
