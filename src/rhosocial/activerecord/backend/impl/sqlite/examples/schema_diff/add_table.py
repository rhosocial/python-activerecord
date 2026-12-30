from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    ColumnUniqueConstraint,
)
from .....expression.objects import Table
from rhosocial.activerecord.backend.impl.sqlite.schema.differ import (  # noqa: E402
    SQLiteSchemaDiffer,
)
from rhosocial.activerecord.backend.schema import (  # noqa: E402
    SyncSchemaSnapshotBuilder,
)
from rhosocial.activerecord.backend.expression.types import (
    IntegerType, TextType,
)
from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    ColumnDefinition,
    ColumnConstraint,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
"""
Schema diff: detect a newly added table.

SQLite does not track column ordinal positions with semantic meaning,
so the default SQLiteSchemaDiffer is sufficient for all comparisons.
"""

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================

config = SQLiteConnectionConfig(database=":memory:")
backend = SQLiteBackend(config)
backend.introspect_and_adapt()
dialect = backend.dialect

# ============================================================
# SECTION: Business Logic (the pattern to learn)
# ============================================================

# Capture snapshot of the empty database
creator = SyncSchemaSnapshotBuilder(backend.introspector, dialect)
snapshot_before = creator.create(schema="main")

# Create a new table
expr = CreateTableStatement(
    dialect=dialect, table=Table(dialect, 'users'), columns=[
        ColumnDefinition(dialect, "id", IntegerType(),
            constraints=[ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))]),
        ColumnDefinition(dialect, "name", TextType(),
            constraints=[ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))]),
        ColumnDefinition(dialect, "email", TextType(),
            constraints=[ColumnConstraint(dialect, branch=ColumnUniqueConstraint(dialect))]),
    ]
)
sql, params = expr.to_sql()
backend.execute(sql, params)

# Capture snapshot after adding the table
snapshot_after = creator.create(schema="main")

# Compare the two snapshots
differ = SQLiteSchemaDiffer()
diff = differ.compare(snapshot_before, snapshot_after)

# ============================================================
# SECTION: Execution (run the expression)
# ============================================================
print(f"Added tables:   {diff.added_tables}")
print(f"Removed tables: {diff.removed_tables}")
print(f"Modified tables:{diff.modified_tables}")
print(f"Diff is empty:  {diff.is_empty}")

# ============================================================
# SECTION: Teardown (necessary for execution, reference only)
# ============================================================
backend.disconnect()