# src/rhosocial/activerecord/backend/dialect/protocols/ddl/database/create_database.py
"""
CreateDatabaseSupport.

``CREATE DATABASE``.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements.ddl_database import CreateDatabaseStatement


@runtime_checkable
class CreateDatabaseSupport(Protocol):
    """``CREATE DATABASE``.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    def supports_database(self) -> bool:
        """Whether the engine accepts the form ``database``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_database(self) -> bool:
        """Whether the engine accepts the form ``create_database``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_if_not_exists(self) -> bool:
        """Whether the engine accepts the form ``database_if_not_exists``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_owner(self) -> bool:
        """Whether the engine accepts the form ``database_owner``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_encoding(self) -> bool:
        """Whether the engine accepts the form ``database_encoding``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_collation(self) -> bool:
        """Whether the engine accepts the form ``database_collation``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_comment(self) -> bool:
        """Whether the engine accepts the form ``database_comment``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_tablespace(self) -> bool:
        """Whether the engine accepts the form ``database_tablespace``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_template(self) -> bool:
        """Whether the engine accepts the form ``database_template``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_connection_limit(self) -> bool:
        """Whether the engine accepts the form ``database_connection_limit``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_database_or_replace(self) -> bool:
        """Whether the engine accepts the form ``database_or_replace``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_create_database_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: CREATE DATABASE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_if_not_exists_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: CREATE DATABASE IF NOT EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_or_replace_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: CREATE OR REPLACE DATABASE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_owner_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the OWNER clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_encoding_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the ENCODING clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_collation_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the COLLATION clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_comment_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the COMMENT clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_tablespace_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the TABLESPACE clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_template_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the TEMPLATE clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_database_connection_limit_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the CONNECTION LIMIT clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_database_statement(self, expr: "CreateDatabaseStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.CreateDatabaseStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
