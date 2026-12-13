from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.expression.predicates.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression import JoinClause
from rhosocial.activerecord.backend.expression.predicates.predicates import IsNullPredicate
from rhosocial.activerecord.backend.expression import SetOperation
from rhosocial.activerecord.backend.expression import functions
from rhosocial.activerecord.backend.expression import (  # noqa: E402
    CTEClause,
    WithStatement,
    GroupByHavingClause,
)
from rhosocial.activerecord.backend.expression.statements import ColumnDefinition, ColumnConstraint
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression import (
    QueryStatement,
    CreateTableStatement,
    InsertStatement,
    ValuesSource,
    ArithmeticOperation,
)
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend

"""
CTE (Common Table Expressions): basic and recursive.
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================

config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
dialect = backend.dialect


create_table = CreateTableStatement(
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
        ColumnDefinition(dialect, "manager_id", IntegerType()),
        ColumnDefinition(dialect, "department", TextType()),
    ],
    if_not_exists=True,
)
sql, params = create_table.to_sql()
backend.execute(sql, params)

# CEO (no manager), two VPs, and three individual contributors
employees_data = [
    (None, "Alice", "Engineering"),  # id=1, CEO
    (1, "Bob", "Engineering"),  # id=2, reports to Alice
    (1, "Carol", "Sales"),  # id=3, reports to Alice
    (2, "Dave", "Engineering"),  # id=4, reports to Bob
    (2, "Eve", "Engineering"),  # id=5, reports to Bob
    (3, "Frank", "Sales"),  # id=6, reports to Carol
]
for manager_id, name, dept in employees_data:
    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "employees"),
        columns=["manager_id", "name", "department"],
        source=ValuesSource(
            dialect,
            [[Parameter(dialect, manager_id), Parameter(dialect, name), Parameter(dialect, dept)]],
        ),
    )
    sql, params = insert_expr.to_sql()
    backend.execute(sql, params)

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# --- Example 1: Basic CTE (WITH clause) ---
# Compute average salary per department, then filter departments above a threshold.
# (We use COUNT here as a stand-in aggregate on the employees table.)

dept_count_cte = CTEClause(
    dialect=dialect,
    name="dept_counts",
    query=QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "department"),
            functions.count(dialect, Column(dialect, "id"), alias="headcount"),
        ],
        from_=NamedRelationRef(dialect, Table(dialect, "employees")),
        group_by_having=GroupByHavingClause(
            dialect,
            group_by=[Column(dialect, "department")],
        ),
    ),
)

basic_cte_query = WithStatement(
    dialect=dialect,
    ctes=[dept_count_cte],
    query=QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "department"),
            Column(dialect, "headcount"),
        ],
        from_=NamedRelationRef(dialect, Table(dialect, "dept_counts")),
    ),
)

sql, params = basic_cte_query.to_sql()
print(f"Basic CTE SQL: {sql}")
print(f"Params: {params}")

# --- Example 2: Recursive CTE for hierarchical data (org chart) ---

# Base case: top-level employees (no manager)
# The CTE columns parameter defines column names, so we don't need AS aliases
base_query = QueryStatement(
    dialect=dialect,
    select=[
        Column(dialect, "id"),
        Column(dialect, "name"),
        Column(dialect, "manager_id"),
        Column(dialect, "department"),
        Parameter(dialect, 0),
    ],
    from_=NamedRelationRef(dialect, Table(dialect, "employees")),
    where=IsNullPredicate(dialect, Column(dialect, "manager_id")),
)

# Recursive case: employees whose manager is already in org_chart
# Use a JOIN between the CTE result and employees table

join_expr = JoinClause(
    dialect=dialect,
    left_table=NamedRelationRef(dialect, Table(dialect, "org_chart"), alias="oc"),
    right_table=NamedRelationRef(dialect, Table(dialect, "employees"), alias="e"),
    join_type="INNER JOIN",
    condition=ComparisonPredicate(
        dialect, "=", Column(dialect, "id", "oc"), Column(dialect, "manager_id", "e")
    ),
)

recursive_query = QueryStatement(
    dialect=dialect,
    select=[
        Column(dialect, "id", "e"),
        Column(dialect, "name", "e"),
        Column(dialect, "manager_id", "e"),
        Column(dialect, "department", "e"),
        ArithmeticOperation(dialect, "add", Column(dialect, "level", "oc"), Parameter(dialect, 1)),
    ],
    from_=join_expr,
)

# Combine base and recursive with UNION ALL
union_all = SetOperation(
    dialect=dialect,
    left=base_query,
    right=recursive_query,
    op="union_all",
)

# Wrap in a CTE and a WITH query
# The columns parameter assigns names to CTE result columns
org_chart_cte = CTEClause(
    dialect=dialect,
    name="org_chart",
    query=union_all,
    columns=["id", "name", "manager_id", "department", "level"],
)

recursive_cte_query = WithStatement(
    dialect=dialect,
    ctes=[org_chart_cte],
    query=QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "id"),
            Column(dialect, "name"),
            Column(dialect, "department"),
            Column(dialect, "level"),
        ],
        from_=NamedRelationRef(dialect, Table(dialect, "org_chart")),
    ),
    recursive=True,
)

sql, params = recursive_cte_query.to_sql()
print(f"Recursive CTE SQL: {sql}")
print(f"Params: {params}")

# ============================================================
# SECTION: Execution (run the expressions)
# ============================================================
options = ExecutionOptions(stmt_type=StatementType.DQL)

# Execute basic CTE
result = backend.execute(basic_cte_query.to_sql()[0], basic_cte_query.to_sql()[1], options=options)
print("\nBasic CTE - department headcounts:")
for row in result.data or []:
    print(f"  {row}")

# Execute recursive CTE
result = backend.execute(
    recursive_cte_query.to_sql()[0], recursive_cte_query.to_sql()[1], options=options
)
print("\nRecursive CTE - org chart:")
for row in result.data or []:
    print(f"  {row}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
backend.disconnect()
