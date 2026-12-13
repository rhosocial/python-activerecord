from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    TableForeignKeyConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.predicates.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.sources.subquery import Subquery
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression import functions
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    QueryStatement,
    Column,
    WhereClause,
)
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    ColumnConstraint,
    TableConstraint,
)
from rhosocial.activerecord.backend.expression import (  # noqa: E402
    CreateTableStatement,
    InsertStatement,
    ValuesSource,
)
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend

"""
Subquery in WHERE clause and FROM clause.
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================

config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
dialect = backend.dialect


departments_table = CreateTableStatement(
    dialect=dialect,
    table_name="departments",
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
    ],
    if_not_exists=True,
)
sql, params = departments_table.to_sql()
backend.execute(sql, params)

employees_table = CreateTableStatement(
    dialect=dialect,
    table_name="employees",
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
        ColumnDefinition(dialect, "department_id", IntegerType()),
        ColumnDefinition(dialect, "salary", FloatType()),
    ],
    table_constraints=[
        TableConstraint(
            dialect,
            branch=TableForeignKeyConstraint(dialect, ["department_id"], "departments", ["id"]),
        ),
    ],
    if_not_exists=True,
)
sql, params = employees_table.to_sql()
backend.execute(sql, params)

departments = [("Engineering",), ("Sales",)]
for dept in departments:
    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "departments"),
        columns=["name"],
        source=ValuesSource(dialect, [[Parameter(dialect, v) for v in dept]]),
    )
    sql, params = insert_expr.to_sql()
    backend.execute(sql, params)

employees = [
    ("Alice", 1, 100000),
    ("Bob", 1, 80000),
    ("Charlie", 2, 90000),
]
for emp in employees:
    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "employees"),
        columns=["name", "department_id", "salary"],
        source=ValuesSource(dialect, [[Parameter(dialect, v) for v in emp]]),
    )
    sql, params = insert_expr.to_sql()
    backend.execute(sql, params)

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# Subquery in WHERE clause: find employees with salary above average
avg_salary_subquery = QueryStatement(
    dialect=dialect,
    select=[functions.avg(dialect, Column(dialect, "salary"))],
    from_=NamedRelationRef(dialect, Table(dialect, "employees")),
)

query = QueryStatement(
    dialect=dialect,
    select=[
        Column(dialect, "name"),
        Column(dialect, "salary"),
    ],
    from_=NamedRelationRef(dialect, Table(dialect, "employees")),
    where=WhereClause(
        dialect,
        condition=ComparisonPredicate(
            ">",
            Column(dialect, "salary"),
            Subquery(dialect, avg_salary_subquery),
        ),
    ),
)

sql, params = query.to_sql()
print(f"SQL: {sql}")
print(f"Params: {params}")

# ============================================================
# SECTION: Execution (run the expression)
# ============================================================
options = ExecutionOptions(stmt_type=StatementType.DQL)
result = backend.execute(sql, params, options=options)
print(f"Rows returned: {len(result.data) if result.data else 0}")
for row in result.data or []:
    print(f"  {row}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
backend.disconnect()
