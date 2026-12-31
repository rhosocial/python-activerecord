# docs/examples/chapter_03_modeling/ddl_source_backend_candidates.py
"""Chapter 3: Modeling Data - UseSqlType Candidates on SQLite

Executable companion to docs/en_US/modeling/ddl_source.md
("Backend Expression Integration") and definition.md Section 1.1.

A UseSqlType marker carries ordered DataType candidates. ModelDDLDeclaration
preserves all of them; the caller that composes the statement holds a concrete
dialect and selects the first candidate it can render ("first renderable wins").
Only core/generic types are used here -- the built-in SQLite backend is the only
backend involved.

Demonstrated:
1. column_data_type() preserves every candidate and its order.
2. The caller binds candidates to a real SQLite dialect and stops at the first
   renderable one.
3. A candidate the dialect cannot render is skipped, and a field whose only
   candidate is incompatible is refused while the statement is composed.
"""

from copy import copy
from typing import Annotated

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedDataTypeError
from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.expression.types import (
    IntegerType,
    TextType,
    VarCharType,
    XmlType,
)
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import column_parts
from rhosocial.activerecord.base import UseSqlType
from rhosocial.activerecord.model import ActiveRecord


class Candidates(ActiveRecord):
    """Two generic candidates in priority order."""

    @classmethod
    def table_name(cls):
        return "candidates"

    __primary_key__ = "id"

    id: Annotated[int, UseSqlType(IntegerType())]
    identifier: Annotated[str, UseSqlType(TextType(), VarCharType(length=64))]


class SkippingFirst(ActiveRecord):
    """The first candidate is a generic type SQLite cannot render."""

    @classmethod
    def table_name(cls):
        return "skipping_first"

    __primary_key__ = "id"

    id: Annotated[int, UseSqlType(IntegerType())]
    identifier: Annotated[str, UseSqlType(XmlType(), TextType(), VarCharType(length=64))]


class IncompatibleOnly(ActiveRecord):
    """No candidate SQLite can render -- the refusal surfaces while composing."""

    @classmethod
    def table_name(cls):
        return "incompatible_only"

    __primary_key__ = "id"

    id: Annotated[int, UseSqlType(IntegerType())]
    value: Annotated[str, UseSqlType(XmlType())]


def bind(dialect, candidate):
    """Bind one declared candidate to the dialect, on a copy (never the model)."""
    bound = copy(candidate)
    bound.dialect = dialect
    return bound


def first_renderable(dialect, model, field):
    """The first declared candidate this dialect can render for *field*."""
    declared = model.column_data_type(field)
    failures = []
    for candidate in declared.data_types:
        bound = bind(dialect, candidate)
        try:
            bound.to_sql()
        except (UnsupportedDataTypeError, TypeError) as exc:
            failures.append(f"{type(candidate).__name__}: {exc}")
            continue
        return bound
    details = "\n  ".join(failures)
    raise ValueError(
        f"{model.__name__}.{field}: no declared candidate can be rendered by "
        f"{dialect.name}:\n  {details}"
    )


def table_statement(dialect, model):
    """A CREATE TABLE for *model*: its key column plus the field declared after it."""
    key_field, value_field = model.ddl_field_names()
    id_type, id_attributes = column_parts(dialect, IntegerType(dialect))
    return CreateTableStatement(
        dialect,
        Table(dialect, model.table_name()),
        columns=[
            ColumnDefinition(
                dialect,
                key_field,
                id_type,
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))
                ],
                attributes=id_attributes,
            ),
            ColumnDefinition(
                dialect,
                value_field,
                first_renderable(dialect, model, value_field),
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))
                ],
            ),
        ],
    )


def rule(title):
    print()
    print(title)
    print("-" * len(title))


def main():
    dialect = SQLiteDialect(version=(3, 53, 0))

    rule("1. The declaration keeps every candidate, in order")
    marker = Candidates.column_data_type("identifier")
    print("  column_data_type('identifier') ->", marker)
    print("  candidates:", [type(t).__name__ for t in marker.data_types])
    print("  marker.data_type (first)     :", type(marker.data_type).__name__)

    rule("2. First renderable wins, candidate by candidate")
    for candidate in marker.data_types:
        try:
            print(f"  {type(candidate).__name__:<12} -> {bind(dialect, candidate).to_sql()[0]}")
        except (UnsupportedDataTypeError, TypeError) as exc:
            print(f"  {type(candidate).__name__:<12} -> refused: {exc}")
    print("  The statement builder stops at the first one that renders: TextType.")
    print("  SQL:", table_statement(dialect, Candidates).to_sql()[0])

    rule("3. An incompatible candidate is skipped, not rewritten")
    skipped = SkippingFirst.column_data_type("identifier")
    print("  candidates:", [type(t).__name__ for t in skipped.data_types])
    print("  SQL:", table_statement(dialect, SkippingFirst).to_sql()[0])
    print("  XmlType has no SQLite formatter, so the next renderable candidate won.")

    rule("4. An incompatible-only field is refused at composition")
    print("  declaration still reads:", IncompatibleOnly.column_data_type("value"))
    try:
        table_statement(dialect, IncompatibleOnly)
    except ValueError as exc:
        lines = str(exc).splitlines()
        print("  refused:", lines[0])
        for line in lines[1:]:
            print("           ", line.strip())
    print("  The declaration collection succeeded; the consumer reported why each")
    print("  candidate failed instead of silently falling back to TEXT.")
    print()


if __name__ == "__main__":
    main()
