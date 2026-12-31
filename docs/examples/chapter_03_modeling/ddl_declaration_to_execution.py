# docs/examples/chapter_03_modeling/ddl_declaration_to_execution.py
"""Chapter 3: Modeling Data - From Declaration to Executed DDL

Executable companion to docs/en_US/modeling/definition.md (Sections 0 and 2.3).

The four steps, in order:

    Annotated declarations
      -> ModelDDLDeclaration   (reads what was declared; dialect-free values)
      -> backend expressions   (CreateTableStatement / ColumnDefinition / CreateIndexStatement)
      -> .to_sql()             (dialect-bound SQL preview / dry run)
      -> execution             (ctx.apply(...) in a migration, or backend.execute(...))

The model states the facts; it never renders SQL. The statements below are
composed explicitly for the dialect this script runs against, and every one of
them is previewed before anything executes. A connectionless SQLiteDialect is
enough for the preview; execution then runs against an in-memory SQLite backend.
"""

from copy import copy
from typing import Annotated

from rhosocial.activerecord.backend.expression import (
    ColumnDefinition,
    CreateIndexStatement,
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType, VarCharType
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.suggestion import column_parts
from rhosocial.activerecord.base import UseComment, UseIndex, UseSqlType
from rhosocial.activerecord.model import ActiveRecord

DDL = ExecutionOptions(stmt_type=StatementType.DDL)


class Note(ActiveRecord):
    """A model with an explicit storage type, an index and a comment declaration."""

    @classmethod
    def table_name(cls):
        return "notes"

    __primary_key__ = "id"

    id: Annotated[int, UseSqlType(IntegerType())]
    title: Annotated[
        str,
        UseSqlType(VarCharType(length=100)),
        UseIndex("idx_notes_title", unique=True),
        UseComment("note title"),
    ]
    body: Annotated[str, UseSqlType(TextType())]


def bound_storage(dialect, model, field):
    """The first storage candidate declared for *field*, bound to *dialect*.

    The declaration is dialect-free, so binding happens on a copy: neither the
    model nor the stored marker is ever mutated.
    """
    declared = model.column_data_type(field)
    if declared is None or not declared.data_types:
        raise ValueError(f"{model.__name__}.{field} declares no storage type")
    bound = copy(declared.data_types[0])
    bound.dialect = dialect
    return bound


def build_table(dialect):
    """The CREATE TABLE this migration executes, composed from the declarations."""
    id_type, id_attributes = column_parts(dialect, IntegerType(dialect))
    return CreateTableStatement(
        dialect,
        Table(dialect, Note.table_name()),
        columns=[
            ColumnDefinition(
                dialect,
                Note.column_name("id"),
                id_type,
                constraints=list(Note.column_constraints("id")),
                attributes=id_attributes,
            ),
            ColumnDefinition(
                dialect,
                Note.column_name("title"),
                bound_storage(dialect, Note, "title"),
                constraints=list(Note.column_constraints("title")),
            ),
            ColumnDefinition(
                dialect,
                Note.column_name("body"),
                bound_storage(dialect, Note, "body"),
                constraints=list(Note.column_constraints("body")),
            ),
        ],
    )


def build_index(dialect):
    """The CREATE INDEX, taken from the index declaration on the ``title`` field."""
    declared = Note.column_indexes("title")[0]
    return CreateIndexStatement(
        dialect,
        index=Index(dialect, declared.name),
        table=Table(dialect, Note.table_name()),
        columns=list(declared.columns),
        unique=declared.unique,
    )


def build_drop(dialect):
    """The DROP TABLE, naming the same table the model declares."""
    return DropTableStatement(dialect, Table(dialect, Note.table_name()), if_exists=True)


def preview(label, statement):
    """Render a statement to SQL without executing it."""
    sql, params = statement.to_sql()
    print(f"{label}:")
    print(f"  SQL    : {sql}")
    print(f"  params : {params}")


def show_declarations():
    """Step 2: read the declarations -- values only, no SQL."""
    constraints = [type(c.branch).__name__ for c in Note.column_constraints("title")]
    declared_indexes = [(index.name, index.unique) for index in Note.column_indexes("title")]
    print("=== Reading the declarations (dialect-free) ===")
    print(f"  ddl_field_names()          : {Note.ddl_field_names()}")
    print(f"  column_data_type('title')  : {Note.column_data_type('title')}")
    print(f"  column_constraints('title'): {constraints}")
    print(f"  column_indexes('title')    : {declared_indexes}")
    print(f"  column_comment('title')    : {Note.column_comment('title')!r}")
    print("  These are declarations, not statements: nothing here is SQL, and no")
    print("  dialect has been consulted yet.")
    print()


def main():
    # Step 3 (preview): a connectionless dialect is enough to render every statement.
    dialect = SQLiteDialect(version=(3, 53, 0))
    show_declarations()

    create = build_table(dialect)
    index = build_index(dialect)
    drop = build_drop(dialect)

    print("=== Dry run: declaration -> statements -> SQL preview ===")
    preview("CREATE TABLE", create)
    preview("CREATE INDEX", index)
    preview("DROP TABLE", drop)
    print("  SQLite has no column-comment grammar, so the declared comment stays a")
    print("  declaration here; a backend that can render it adds a comment statement.")
    print("  Nothing above was executed; no database has been opened.")
    print()

    # Step 4: bind a real backend and execute the same statements.
    config = SQLiteConnectionConfig(database=":memory:")
    Note.configure(config, SQLiteBackend)
    backend = Note.backend()

    print("=== Execution: in-memory SQLite backend ===")
    backend.execute(*create.to_sql(), options=DDL)
    backend.execute(*index.to_sql(), options=DDL)
    backend.introspector.clear_cache()
    tables = [table.name for table in backend.introspector.list_tables()]
    print(f"  tables after create : {tables}")
    found = [idx.name for idx in backend.introspector.list_indexes("notes")]
    print(f"  indexes on notes    : {found}")

    backend.execute(*drop.to_sql(), options=DDL)
    backend.introspector.clear_cache()
    tables = [table.name for table in backend.introspector.list_tables()]
    print(f"  tables after drop   : {tables}")
    print()
    print("=== The declaration, the statements and the execution stayed separate:")
    print("    the same statements were previewed before any of them were run. ===")
    print("    In a migration, these statements go through ctx.apply(...), which")
    print("    records them for --dry-run instead of executing them.")
    print()


if __name__ == "__main__":
    main()
