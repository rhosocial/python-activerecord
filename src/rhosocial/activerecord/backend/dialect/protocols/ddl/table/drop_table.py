# src/rhosocial/activerecord/backend/dialect/protocols/ddl/table/drop_table.py
"""
DropTableSupport.

``DROP TABLE``.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import TYPE_CHECKING, Protocol, Tuple, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        DropTableStatement,
    )


@runtime_checkable
class DropTableSupport(Protocol):
    """``DROP TABLE``.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    __capability_group__ = "drop_table"

    def supports_drop_table(self) -> bool:
        """Whether the engine accepts the form ``drop_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_if_exists_table(self) -> bool:
        """Whether the engine accepts the form ``if_exists_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_drop_table_cascade(self) -> bool:
        """Whether the engine accepts the form ``drop_table_cascade``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_drop_table_restrict(self) -> bool:
        """Whether the engine accepts the form ``drop_table_restrict``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_purge_on_drop_table(self) -> bool:
        """Whether the engine accepts the form ``purge_on_drop_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_drop_table_if_exists_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE IF EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_table_cascade_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE CASCADE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_table_restrict_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE RESTRICT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_table_purge_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE PURGE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_drop_table_statement(self, expr: "DropTableStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.DropTableStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
