# src/rhosocial/activerecord/backend/dialect/protocols/ddl/table/alter_table.py
"""
AlterTableSupport.

``ALTER TABLE`` -- change a table that already exists.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        AlterTableStatement,
    )


@runtime_checkable
class AlterTableSupport(Protocol):
    """``ALTER TABLE`` -- change a table that already exists.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    def supports_alter_table(self) -> bool:
        """Whether the engine accepts the form ``alter_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_rename_table(self) -> bool:
        """Whether the engine accepts the form ``rename_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_rename_column(self) -> bool:
        """Whether the engine accepts the form ``rename_column``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_alter_column_type(self) -> bool:
        """Whether the shared ``AlterColumnAction(SET DATA TYPE)`` is renderable.

        This answers a **spelling** question, not the feature question "can a
        column's type be changed". The node carries only the new type, so a
        backend whose grammar needs the complete column definition (MySQL's
        ``MODIFY COLUMN``, ClickHouse's ``MODIFY COLUMN``, SQLite's rebuild)
        answers ``False`` and its formatter refuses; the feature is then
        reached through the backend's own alter-table suggestion. A backend
        whose formatter does implement the node -- in the standard spelling or
        its own, like Firebird's ``ALTER COLUMN ... TYPE`` -- answers ``True``.

        Defaults to ``False``; a dialect whose formatter implements it returns
        ``True``.
        """
        ...  # pragma: no cover

    def supports_alter_column_default(self) -> bool:
        """Whether the engine accepts ``ALTER COLUMN ... SET/DROP DEFAULT``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        Separate from nullability because the two syntax families are gated
        independently (e.g. ClickHouse sets defaults but has no NOT NULL clause).
        """
        ...  # pragma: no cover

    def supports_alter_column_nullability(self) -> bool:
        """Whether the engine accepts ``ALTER COLUMN ... SET/DROP NOT NULL``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_alter_table_index_actions(self) -> bool:
        """Whether the engine accepts the form ``alter_table_index_actions``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def format_alter_table_statement(self, expr: "AlterTableStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.AlterTableStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
