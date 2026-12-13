from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    ColumnUniqueConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import ColumnDefinition, ColumnConstraint
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.value_types.wildcards import AllColumnsWildcard
from rhosocial.activerecord.backend.impl.sqlite.expression.statements.dml import (  # noqa: E402
    SQLiteInsertStatement,
)
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    ValuesSource,
    QueryStatement,
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType

"""
UPSERT (INSERT OR REPLACE / INSERT OR IGNORE) - SQLite.

This example demonstrates:
1. INSERT OR REPLACE - replaces existing row on conflict
2. INSERT OR IGNORE - silently ignores rows that would cause conflict
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================

config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
dialect = backend.dialect


create_table = CreateTableStatement(
    dialect=dialect,
    table=Table(dialect, "users"),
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
            "username",
            TextType(),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                ColumnConstraint(dialect, branch=ColumnUniqueConstraint(dialect)),
            ],
        ),
        ColumnDefinition(
            dialect,
            "email",
            TextType(),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
            ],
        ),
        ColumnDefinition(dialect, "login_count", IntegerType()),
    ],
    if_not_exists=True,
)
sql, params = create_table.to_sql()
print(f"Create table SQL: {sql}")
backend.execute(sql, params)

# Insert initial data
insert_initial = InsertStatement(
    dialect=dialect,
    into=Table(dialect, "users"),
    columns=["username", "email", "login_count"],
    source=ValuesSource(
        [
            [
                Parameter(dialect, "alice"),
                Parameter(dialect, "alice@example.com"),
                Parameter(dialect, 5),
            ],
            [
                Parameter(dialect, "bob"),
                Parameter(dialect, "bob@example.com"),
                Parameter(dialect, 3),
            ],
        ],
    ),
)
sql, params = insert_initial.to_sql()
backend.execute(sql, params)

# Verify initial data
verify_query = QueryStatement(
    dialect=dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
)
options = ExecutionOptions(stmt_type=StatementType.DQL)
sql, params = verify_query.to_sql()
result = backend.execute(sql, params, options=options)
print("Initial data:")
for row in result.data or []:
    print(f"  {row}")

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# --- INSERT OR REPLACE ---
# INSERT OR REPLACE deletes the existing conflicting row and inserts the new one.
# Note: This resets any columns NOT provided in the insert to their defaults.
# Use SQLiteInsertStatement(or_replace=True) to enable this SQLite-specific syntax.
insert_or_replace = SQLiteInsertStatement(
    dialect=dialect,
    into="users",
    columns=["username", "email", "login_count"],
    source=ValuesSource(
        [
            # 'alice' already exists with id=1; OR REPLACE will delete old row and insert new one
            [
                Parameter(dialect, "alice"),
                Parameter(dialect, "alice_new@example.com"),
                Parameter(dialect, 0),
            ],
        ],
    ),
    or_replace=True,
)
sql, params = insert_or_replace.to_sql()
print(f"\nINSERT OR REPLACE SQL: {sql}")
print(f"Params: {params}")

# --- INSERT OR IGNORE ---
# INSERT OR IGNORE silently skips rows that would cause constraint violations.
# Use SQLiteInsertStatement(or_ignore=True) to enable this SQLite-specific syntax.
insert_or_ignore = SQLiteInsertStatement(
    dialect=dialect,
    into="users",
    columns=["username", "email", "login_count"],
    source=ValuesSource(
        [
            # 'bob' already exists; OR IGNORE will skip this row
            [
                Parameter(dialect, "bob"),
                Parameter(dialect, "bob_new@example.com"),
                Parameter(dialect, 10),
            ],
            # 'charlie' does not exist; this row will be inserted normally
            [
                Parameter(dialect, "charlie"),
                Parameter(dialect, "charlie@example.com"),
                Parameter(dialect, 1),
            ],
        ],
    ),
    or_ignore=True,
)
sql, params = insert_or_ignore.to_sql()
print(f"\nINSERT OR IGNORE SQL: {sql}")
print(f"Params: {params}")

# ============================================================
# SECTION: Execution (run the expression)
# ============================================================

# Execute INSERT OR REPLACE
sql, params = insert_or_replace.to_sql()
result = backend.execute(sql, params)
print(f"\nINSERT OR REPLACE affected rows: {result.affected_rows}")

# Verify after INSERT OR REPLACE: alice's id changed (old row deleted, new row inserted)
sql, params = verify_query.to_sql()
result = backend.execute(sql, params, options=options)
print("After INSERT OR REPLACE:")
for row in result.data or []:
    print(f"  {row}")

# Execute INSERT OR IGNORE
sql, params = insert_or_ignore.to_sql()
result = backend.execute(sql, params)
print(f"\nINSERT OR IGNORE affected rows: {result.affected_rows}")

# Verify after INSERT OR IGNORE: bob unchanged, charlie added
sql, params = verify_query.to_sql()
result = backend.execute(sql, params, options=options)
print("After INSERT OR IGNORE:")
for row in result.data or []:
    print(f"  {row}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
drop_expr = DropTableStatement(dialect=dialect, table=Table(dialect, "users"), if_exists=True)
sql, params = drop_expr.to_sql()
backend.execute(sql, params)
backend.disconnect()

# ============================================================
# SECTION: Summary
# ============================================================
# Key points:
# 1. Use SQLiteInsertStatement(or_replace=True) for INSERT OR REPLACE
#    - Deletes existing row on conflict and inserts new row
#    - Auto-increment ID and unspecified columns are reset to defaults
# 2. Use SQLiteInsertStatement(or_ignore=True) for INSERT OR IGNORE
#    - Silently skips rows that would cause UNIQUE/PRIMARY KEY constraint violations
#    - Other rows in the same batch are still inserted
# 3. Cannot combine or_replace/or_ignore with on_conflict (OnConflictClause)
#    - Use either SQLite-specific OR syntax OR standard ON CONFLICT, not both
