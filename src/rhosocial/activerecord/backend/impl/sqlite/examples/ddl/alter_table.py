from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (  # noqa: E402
    AddColumnAction,
    RenameColumnAction,
)
from rhosocial.activerecord.backend.expression import (  # noqa: E402
    AlterTableStatement,
    ColumnDefinition,
)
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression import (  # noqa: E402
    CreateTableStatement,
    InsertStatement,
    ValuesSource,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.expression.statements import ColumnDefinition, ColumnConstraint

"""
Alter table: add column, rename column, drop column.

Note: SQLite does not support multiple actions in a single ALTER TABLE statement.
Each action must be executed separately.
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
    ],
    if_not_exists=True,
)
sql, params = create_table.to_sql()
backend.execute(sql, params)

insert_expr = InsertStatement(
    dialect=dialect,
    into=Table(dialect, "users"),
    columns=["name"],
    source=ValuesSource(dialect, [[Parameter(dialect, "Alice")]]),
)
sql, params = insert_expr.to_sql()
backend.execute(sql, params)

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# Add a new column (separate statement for SQLite)
add_col_action = AddColumnAction(
    dialect=dialect,
    column=ColumnDefinition(
        dialect,
        name="email",
        data_type=TextType(),
    ),
)

add_col_expr = AlterTableStatement(
    dialect=dialect,
    table_name="users",
    action=add_col_action,
)

sql, params = add_col_expr.to_sql()
print(f"SQL (Add Column): {sql}")
print(f"Params: {params}")
backend.execute(sql, params)
print("Column added successfully")

# Rename a column (separate statement for SQLite)
rename_action = RenameColumnAction(
    dialect=dialect,
    old_name="name",
    new_name="full_name",
)

rename_expr = AlterTableStatement(
    dialect=dialect,
    table_name="users",
    action=rename_action,
)

sql, params = rename_expr.to_sql()
print(f"SQL (Rename Column): {sql}")
print(f"Params: {params}")

# ============================================================
# SECTION: Execution (run the expression)
# ============================================================
backend.execute(sql, params)
print("Column renamed successfully")

# Verify using introspector
columns = backend.introspector.list_columns("users")
print("Table structure:")
for col in columns:
    print(f"  {col.name} {col.data_type}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
backend.disconnect()
