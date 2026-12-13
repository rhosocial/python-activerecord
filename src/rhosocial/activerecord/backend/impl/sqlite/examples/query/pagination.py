from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.value_types.wildcards import AllColumnsWildcard
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    QueryStatement,
    LimitOffsetClause,
    OrderByClause,
)
from rhosocial.activerecord.backend.expression.statements import ColumnDefinition, ColumnConstraint
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression import (  # noqa: E402
    CreateTableStatement,
    InsertStatement,
    ValuesSource,
    DropTableStatement,
)
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend

"""
Pagination using LIMIT/OFFSET - SQLite.

This example demonstrates:
1. Basic LIMIT clause
2. LIMIT with OFFSET for pagination
3. Iterating through pages of results
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================

config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
dialect = backend.dialect


create_table = CreateTableStatement(
    dialect=dialect,
    table=Table(dialect, "articles"),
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
        ColumnDefinition(dialect, "title", TextType()),
        ColumnDefinition(dialect, "author", TextType()),
    ],
    if_not_exists=True,
)
sql, params = create_table.to_sql()
backend.execute(sql, params)

articles = [
    ("Introduction to SQL", "Alice"),
    ("Advanced Joins", "Bob"),
    ("Subquery Patterns", "Alice"),
    ("Window Functions", "Charlie"),
    ("CTE Deep Dive", "Bob"),
    ("Indexing Strategies", "Alice"),
    ("Query Optimization", "Charlie"),
    ("Transaction Isolation", "Bob"),
    ("JSON in SQLite", "Alice"),
    ("Recursive CTEs", "Charlie"),
]
for title, author in articles:
    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "articles"),
        columns=["title", "author"],
        source=ValuesSource(dialect, [[Parameter(dialect, title), Parameter(dialect, author)]]),
    )
    sql, params = insert_expr.to_sql()
    backend.execute(sql, params)

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# 1. Basic LIMIT - get first N rows
query_limit = QueryStatement(
    dialect=dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "articles")),
    order_by=OrderByClause(dialect, expressions=[(Column(dialect, "id"), "ASC")]),
    limit_offset=LimitOffsetClause(dialect, limit=3),
)
sql, params = query_limit.to_sql()
print(f"LIMIT 3 SQL: {sql}")
print(f"Params: {params}")

# 2. LIMIT with OFFSET - pagination
# Page 1: offset=0, limit=3
# Page 2: offset=3, limit=3
# Page 3: offset=6, limit=3
# Page 4: offset=9, limit=3
page_size = 3
page_number = 2
offset = (page_number - 1) * page_size

query_page = QueryStatement(
    dialect=dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "articles")),
    order_by=OrderByClause(dialect, expressions=[(Column(dialect, "id"), "ASC")]),
    limit_offset=LimitOffsetClause(dialect, limit=page_size, offset=offset),
)
sql, params = query_page.to_sql()
print(f"\nPage {page_number} SQL: {sql}")
print(f"Params: {params}")

# ============================================================
# SECTION: Execution (run the expression)
# ============================================================
options = ExecutionOptions(stmt_type=StatementType.DQL)

# Execute basic LIMIT
result = backend.execute(*query_limit.to_sql(), options=options)
print(f"\nLIMIT 3 result ({len(result.data)} rows):")
for row in result.data or []:
    print(f"  {row}")

# Execute page 2
result = backend.execute(*query_page.to_sql(), options=options)
print(f"\nPage {page_number} result ({len(result.data)} rows):")
for row in result.data or []:
    print(f"  {row}")

# Page through all results
print("\nAll pages:")
total_pages = -(-len(articles) // page_size)  # ceil division
for page in range(1, total_pages + 1):
    offset = (page - 1) * page_size
    query = QueryStatement(
        dialect=dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=NamedRelationRef(dialect, Table(dialect, "articles")),
        order_by=OrderByClause(dialect, expressions=[(Column(dialect, "id"), "ASC")]),
        limit_offset=LimitOffsetClause(dialect, limit=page_size, offset=offset),
    )
    result = backend.execute(*query.to_sql(), options=options)
    rows = result.data or []
    print(f"  Page {page}/{total_pages}: {len(rows)} rows - {[r['title'] for r in rows]}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
drop_expr = DropTableStatement(dialect=dialect, table=Table(dialect, "articles"), if_exists=True)
sql, params = drop_expr.to_sql()
backend.execute(sql, params)
backend.disconnect()
