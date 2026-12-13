from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefinition,
)
from rhosocial.activerecord.backend.expression.predicates.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    DropTableStatement,
    InsertStatement,
    QueryStatement,
    ValuesSource,
    WhereClause,
)

"""
Quick Start: Connect to SQLite and execute queries.

This example demonstrates:
1. How to establish a connection to SQLite
2. How to view connection information
3. How to execute expression-based queries
4. How to access query results and handle transactions
"""

# ============================================================
# SECTION: Connection Setup
# ============================================================


config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(connection_config=config)
backend.connect()
dialect = backend.dialect

dql_options = ExecutionOptions(stmt_type=StatementType.DQL)
ddl_options = ExecutionOptions(stmt_type=StatementType.DDL)


def execute_expression(expression, options=None):
    sql, params = expression.to_sql()
    print(f"SQL: {sql}")
    print(f"Params: {params}")
    return backend.execute(sql, params, options=options)


def create_demo_tables():
    users_table = CreateTableStatement(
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
                attributes=TableMigrationManager.integer_auto_increment_parts(
                    dialect, IntegerType()
                )[1],
            ),
            ColumnDefinition(
                dialect,
                "name",
                TextType(),
                constraints=[ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))],
            ),
            ColumnDefinition(dialect, "status", TextType()),
        ],
        if_not_exists=True,
    )
    execute_expression(users_table, ddl_options)

    logs_table = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "logs"),
        columns=[
            ColumnDefinition(
                dialect,
                "id"[0],
                TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType())[0],
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                    ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                ],
                attributes=TableMigrationManager.integer_auto_increment_parts(
                    dialect, IntegerType()
                )[1],
            ),
            ColumnDefinition(
                dialect,
                "message",
                TextType(),
                constraints=[ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))],
            ),
        ],
        if_not_exists=True,
    )
    execute_expression(logs_table, ddl_options)


def seed_demo_data():
    insert_users = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "users"),
        columns=["name", "status"],
        source=ValuesSource(
            [
                [Parameter(dialect, "Alice"), Parameter(dialect, "active")],
                [Parameter(dialect, "Bob"), Parameter(dialect, "inactive")],
            ],
        ),
    )
    execute_expression(insert_users)


create_demo_tables()
seed_demo_data()

# ============================================================
# SECTION: View Connection Information
# ============================================================
print(f"Database: {config.database}")
print(f"Is memory: {config.database == ':memory:'}")

# ============================================================
# SECTION: Execute Queries
# ============================================================
query = QueryStatement(
    dialect=dialect,
    select=[
        Column(dialect, "id"),
        Column(dialect, "name"),
        Column(dialect, "status"),
    ],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=WhereClause(
        dialect,
        condition=ComparisonPredicate(
            "=",
            Column(dialect, "status"),
            Parameter(dialect, "active"),
        ),
    ),
)
result = execute_expression(query, dql_options)

# ============================================================
# SECTION: Access Query Results
# ============================================================
print(f"Result data: {result.data}")
print(f"Rows: {result.affected_rows}")
print(f"Duration: {result.duration:.3f}s")
print(f"Last insert ID: {result.last_insert_id}")

if result.data:
    row = result.data[0]
    print(f"Value from first row: {row['name']}")

# ============================================================
# SECTION: Execute Parameterized Queries (Recommended)
# ============================================================
filtered_query = QueryStatement(
    dialect=dialect,
    select=[
        Column(dialect, "id"),
        Column(dialect, "name"),
        Column(dialect, "status"),
    ],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=WhereClause(
        dialect,
        condition=ComparisonPredicate(
            "=",
            Column(dialect, "id"),
            Parameter(dialect, 1),
        )
        & ComparisonPredicate(
            "=",
            Column(dialect, "status"),
            Parameter(dialect, "active"),
        ),
    ),
)
result = execute_expression(filtered_query, dql_options)
print(f"Parameterized query result: {result.data}")

# ============================================================
# SECTION: Handle Transactions
# ============================================================
with backend.transaction():
    insert_log = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "logs"),
        columns=["message"],
        source=ValuesSource(dialect, [[Parameter(dialect, "quickstart transaction")]]),
    )
    execute_expression(insert_log)

logs_query = QueryStatement(
    dialect=dialect,
    select=[Column(dialect, "id"), Column(dialect, "message")],
    from_=NamedRelationRef(dialect, Table(dialect, "logs")),
)
result = execute_expression(logs_query, dql_options)
print(f"Transaction result: {result.data}")

# ============================================================
# SECTION: Error Handling
# ============================================================
try:
    invalid_query = QueryStatement(
        dialect=dialect,
        select=[Column(dialect, "id")],
        from_=NamedRelationRef(dialect, Table(dialect, "nonexistent_table")),
    )
    execute_expression(invalid_query, dql_options)
except Exception as error:
    print(f"Error: {error}")

# ============================================================
# SECTION: Disconnect
# ============================================================
drop_logs = DropTableStatement(dialect=dialect, table=Table(dialect, "logs"), if_exists=True)
execute_expression(drop_logs, ddl_options)

drop_users = DropTableStatement(dialect=dialect, table=Table(dialect, "users"), if_exists=True)
execute_expression(drop_users, ddl_options)

backend.disconnect()

# ============================================================
# SECTION: Summary
# ============================================================
# Key points:
# 1. Create SQLiteConnectionConfig with a database path or ':memory:'
# 2. Create SQLiteBackend with the config and call backend.connect()
# 3. Use expressions to create schema, insert data, and query data
# 4. Use backend.transaction() for transaction control
# 5. Access QueryResult.data for returned rows
# 6. Disconnect when done
