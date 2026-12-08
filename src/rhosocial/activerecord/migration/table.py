# src/rhosocial/activerecord/migration/table.py
"""One table's migration: create, alter and drop planned from model classes.

The three operations are the lifecycle of a single table:

* ``create`` is the start point -- one concrete ActiveRecord class is enough;
* ``alter`` is a state transformation -- the OLD and the NEW class declare the
  two states, and their difference becomes ALTER statements;
* ``drop`` is the end point -- one concrete ActiveRecord class is enough.

Planning only: the returned statements are core expression instances, ready for
``MigrationContext.apply`` (or ``AsyncMigrationContext.apply``). This module
composes the existing builders -- ``base.derivation`` for CREATE/DROP and
``migration.schema_change`` for ALTER -- instead of introducing a parallel DDL
path::

    migration = TableMigration.alter(OldUser, NewUser, backend.dialect)
    ctx.apply(migration.statements)
    # Multi-step points, if any, stay visible on migration.plan:
    resolve_suggestions(migration.plan, backend.dialect)
    ctx.apply(migration.executable_statements())

Partitioning is deliberately not part of this flow yet, and the extension
points are the values the flow already carries:

* CREATE keeps the model's ``table_partition()`` declaration in the
  ``CreateTableStatement``, so an initial partition travels with the table;
* ALTER keeps a ``PartitionSchemeChangeSuggestion`` point in
  ``TableMigration.plan.suggestion_points`` when the declarations differ, so a
  later phase can resolve it without changing the diff;
* DROP will need to decide whether partition objects are dropped with the
  table, which is an extra statement the plan can gain without touching the
  ordinary ``DROP TABLE`` answer.

Partition maintenance (define subpartition, attach, adjust, ...) is its own
operation family and does not belong here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple, TYPE_CHECKING

from ..base.derivation import (
    build_create_table_statements,
    build_drop_table_statements,
)
from .schema_change import ChangePlan, plan_changes

if TYPE_CHECKING:  # pragma: no cover
    from ..base.ddl import ModelDDLDeclaration

__all__ = ["TableMigration", "TableMigrationOperation"]


class TableMigrationOperation(str, Enum):
    """Which point of a table's lifecycle a migration covers."""

    __str__ = str.__str__

    CREATE = "create"
    ALTER = "alter"
    DROP = "drop"


@dataclass(frozen=True)
class TableMigration:
    """The planned statements for one table migration.

    ``statements`` are core expression instances, one action per statement.
    ``plan`` is kept for ALTER: it is the ``ChangePlan`` the statements came
    from, and its ``suggestion_points`` are the multi-step decisions a backend
    suggestion resolves (``resolve_suggestions(plan, dialect)`` appends the
    resolved chain to ``plan.statements``). CREATE and DROP have no plan --
    they are complete from one model class.
    """

    operation: TableMigrationOperation
    table_name: str
    statements: Tuple[Any, ...] = ()
    plan: Optional[ChangePlan] = None

    @property
    def suggestion_points(self) -> Tuple[Any, ...]:
        """The ALTER plan's unresolved decision points (empty for CREATE/DROP)."""
        if self.plan is None:
            return ()
        return tuple(self.plan.suggestion_points)

    @property
    def is_empty(self) -> bool:
        """Whether the migration has nothing to execute."""
        return not self.statements and not self.suggestion_points

    def executable_statements(self) -> Tuple[Any, ...]:
        """The chain to execute, including points resolved after planning.

        ``statements`` is the snapshot taken when the migration was planned.
        An ALTER's ``plan`` is the live object ``resolve_suggestions`` appends
        to, so this method is the one to use after resolving.
        """
        if self.plan is not None:
            return tuple(self.plan.statements)
        return self.statements

    # -- lifecycle entry points -----------------------------------------

    @classmethod
    def create(
        cls,
        model: "ModelDDLDeclaration",
        dialect: Any,
        *,
        prefer_inline: Optional[bool] = None,
    ) -> "TableMigration":
        """Plan the CREATE TABLE start point from one model class.

        ``prefer_inline`` overrides the backend's own CREATE layout suggestion
        (inline indexes/comments vs. separate statements); ``None`` asks it.
        The model's ``table_partition()`` declaration, when present, stays on
        the CREATE statement -- the initial partition travels with the table.
        """
        statements = build_create_table_statements(
            model, dialect, prefer_inline=prefer_inline
        )
        return cls(
            operation=TableMigrationOperation.CREATE,
            table_name=model.table_name(),
            statements=tuple(statements),
        )

    @classmethod
    def alter(
        cls,
        old_model: "ModelDDLDeclaration",
        new_model: "ModelDDLDeclaration",
        dialect: Any,
    ) -> "TableMigration":
        """Plan the ALTER TABLE transformation from OLD to NEW.

        The two classes declare two states of the same table; the difference
        becomes single-action ALTER statements through the existing
        schema-change planner. Changes that need a backend strategy stay as
        frozen suggestion points on ``plan`` rather than being guessed here.
        """
        if old_model.table_name() != new_model.table_name():
            raise ValueError(
                f"alter compares two declarations of one table: "
                f"{old_model.table_name()!r} != {new_model.table_name()!r}. "
                f"A table rename is not an ALTER."
            )
        plan = plan_changes(old_model, new_model, dialect)
        return cls(
            operation=TableMigrationOperation.ALTER,
            table_name=new_model.table_name(),
            statements=tuple(plan.statements),
            plan=plan,
        )

    @classmethod
    def drop(
        cls,
        model: "ModelDDLDeclaration",
        dialect: Any,
        *,
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> "TableMigration":
        """Plan the DROP TABLE end point from one model class.

        The flags mirror ``DropTableStatement``; whether the dialect renders
        them stays its own capability answer. The chain is ordered by the
        backend's DROP suggestion (dependents, table, sequences), but with no
        dependent facts it is the single DROP TABLE statement.
        """
        statements = build_drop_table_statements(
            model,
            dialect,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )
        return cls(
            operation=TableMigrationOperation.DROP,
            table_name=model.table_name(),
            statements=tuple(statements),
        )
