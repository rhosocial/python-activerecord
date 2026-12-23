# src/rhosocial/activerecord/backend/dialect/protocols/ddl/table/create_table.py
"""
CreateTableSupport.

``CREATE TABLE`` with an explicit column list.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import TYPE_CHECKING, Protocol, Tuple, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        CreateTableOptions,
        CreateTableStatement,
        TableCommentClause,
    )


@runtime_checkable
class CreateTableSupport(Protocol):
    """``CREATE TABLE`` with an explicit column list.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    __capability_group__ = "create_table"

    def supports_create_table(self) -> bool:
        """Whether the engine accepts the form ``create_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_temporary_table(self) -> bool:
        """Whether the engine accepts the form ``temporary_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_if_not_exists_table(self) -> bool:
        """Whether the engine accepts the form ``if_not_exists_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_or_replace_table(self) -> bool:
        """Whether the engine accepts the form ``create_or_replace_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_unlogged_table(self) -> bool:
        """Whether the engine accepts the form ``unlogged_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_transient_table(self) -> bool:
        """Whether the engine accepts the form ``transient_table``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_table_tablespace(self) -> bool:
        """Whether the engine accepts the form ``table_tablespace``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_table_comment(self) -> bool:
        """Whether the engine accepts the form ``table_comment``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_inline_index(self) -> bool:
        """Whether the engine accepts the form ``inline_index``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_table_inheritance(self) -> bool:
        """Whether the engine accepts the form ``table_inheritance``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_create_table_temporary_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: TEMPORARY tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_table_if_not_exists_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: CREATE TABLE IF NOT EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_table_tablespace_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: table TABLESPACE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_table_inheritance_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: table inheritance is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_table_options_or_replace_supported(
        self, expr: "CreateTableOptions"
    ) -> bool:
        """One check: CREATE OR REPLACE TABLE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_table_comment_supported(self, expr: "TableCommentClause") -> bool:
        """One check: inline table comments are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_table_statement(self, expr: "CreateTableStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.CreateTableStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover

    def format_create_table_options(self, expr: "CreateTableOptions") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.CreateTableOptions`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover

    def format_table_comment(self, expr: str) -> Tuple[str, tuple]:
        """Mirror of the dialect method; see the concrete implementation."""
        ...  # pragma: no cover

    def format_table_comment_clause(self, expr: "TableCommentClause") -> Tuple[str, tuple]:
        """Mirror of the dialect method; see the concrete implementation."""
        ...  # pragma: no cover
