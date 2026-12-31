# docs/examples/migration/migration_models.py
"""Importable model + migration functions used by the CLI example.

Kept in a separate module because the CLI resolves migration functions and the
model by fully qualified name (module:Class / module:function), which requires
an importable module rather than __main__.

The model is the declaration surface; each migration composes its own statements
with the backend expression API, so nothing renders DDL from the model.
"""

from typing import Annotated, Optional

from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.migration import migration, MigrationDirection
from rhosocial.activerecord.backend.suggestion import column_parts
from rhosocial.activerecord.base import (
    IdentityAttribute,
    UseColumnAttributes,
    UseSqlType,
)
from rhosocial.activerecord.model import ActiveRecord


# The model's configured backend supplies the connection to the CLI via --model.
class CliUser(ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "cli_users"

    id: Annotated[
        Optional[int],
        UseSqlType(IntegerType()),
        UseColumnAttributes(IdentityAttribute()),
    ] = None
    name: Annotated[str, UseSqlType(VarCharType(length=64))]


@migration("v001_create_cli_users")
def create_cli_users(ctx):
    dialect = ctx.backend.dialect
    if ctx.direction == MigrationDirection.UP:
        id_type, id_attributes = column_parts(dialect, IntegerType(dialect))
        ctx.apply(
            CreateTableStatement(
                dialect,
                Table(dialect, CliUser.table_name()),
                [
                    ColumnDefinition(
                        dialect,
                        "id",
                        id_type,
                        constraints=[
                            ColumnConstraint(
                                dialect, branch=ColumnPrimaryKeyConstraint(dialect)
                            )
                        ],
                        attributes=id_attributes,
                    ),
                    ColumnDefinition(
                        dialect,
                        "name",
                        VarCharType(dialect, 64),
                        constraints=[
                            ColumnConstraint(
                                dialect, branch=ColumnNotNullConstraint(dialect)
                            )
                        ],
                    ),
                ],
            )
        )
    else:
        ctx.apply(
            DropTableStatement(dialect, Table(dialect, CliUser.table_name()), if_exists=True)
        )
