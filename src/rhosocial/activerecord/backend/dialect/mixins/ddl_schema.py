# src/rhosocial/activerecord/backend/dialect/mixins/ddl_schema.py
"""Schema DDL: one domain's capability switches, validators and formatters."""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Schema

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import CreateSchemaStatement
    from ...expression.statements.ddl_schema import DropSchemaStatement


class SchemaMixin:
    __capability_kind__ = "container"

    def supports_schema(self) -> bool:
        """Whether the database models named schema namespaces at all.

        A DDL-side switch: it answers whether schemas exist in the engine, which
        is what decides whether ``CREATE SCHEMA`` can be offered at all. Whether a
        name may be *qualified* with a schema is a separate question with its own
        switch on the naming side --
        :meth:`~.schema_namespace.NamespaceMixin.supports_schema_qualification` --
        and an engine may answer the two differently.

        Umbrella over the granular ``supports_create_schema`` /
        ``supports_drop_schema`` flags below. Backends without namespaces (SQLite,
        Firebird) keep this ``False``; PostgreSQL, SQL Server, Oracle, Snowflake
        and the MySQL family return ``True``.
        """
        return False

    def supports_create_schema(self) -> bool:
        """Whether CREATE SCHEMA is supported.

        Defaults to False.
        """
        return False

    def supports_schema_if_not_exists(self) -> bool:
        """Whether CREATE SCHEMA IF NOT EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_schema_authorization(self) -> bool:
        """Whether AUTHORIZATION clause is supported.

        Defaults to False.
        """
        return False

    def validate_create_schema_supported(self, expr: "CreateSchemaStatement") -> bool:
        """One check: CREATE SCHEMA is supported. Returns True or raises."""
        if not self.supports_create_schema():
            raise UnsupportedFeatureError(
                self.name, "CREATE SCHEMA", f"{self.name} does not support CREATE SCHEMA."
            )
        return True

    def validate_create_schema_if_not_exists_supported(self, expr: "CreateSchemaStatement") -> bool:
        """One check: CREATE SCHEMA IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_schema_if_not_exists():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE SCHEMA IF NOT EXISTS",
                f"{self.name} does not support CREATE SCHEMA IF NOT EXISTS.",
            )
        return True

    def validate_create_schema_authorization_supported(self, expr: "CreateSchemaStatement") -> bool:
        """One check: CREATE SCHEMA AUTHORIZATION is supported. Returns True or raises."""
        if expr.authorization and not self.supports_schema_authorization():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE SCHEMA AUTHORIZATION",
                f"{self.name} does not support CREATE SCHEMA AUTHORIZATION.",
            )
        return True

    def format_create_schema_statement(self, expr: "CreateSchemaStatement") -> Tuple[str, tuple]:
        """Format CREATE SCHEMA statement per SQL standard.

        Args:
            expr: CreateSchemaStatement carrying the schema name, optional
                ``if_not_exists`` flag, and optional ``authorization`` owner.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateSchemaStatement.schema`` is not a Schema. Another
            object kind would have had its own name formatted as the schema's.
            UnsupportedFeatureError: If the dialect does not support
                CREATE SCHEMA or specific clauses.
        """
        if not isinstance(expr.schema, Schema):
            raise TypeError(
                f"CreateSchemaStatement.schema must be a Schema, "
                f"got {type(expr.schema).__name__}"
            )
        self.validate_create_schema_supported(expr)
        self.validate_create_schema_if_not_exists_supported(expr)
        self.validate_create_schema_authorization_supported(expr)
        parts = ["CREATE SCHEMA"]
        if expr.if_not_exists:
            parts.append("IF NOT EXISTS")
        parts.append(expr.schema.to_sql()[0])
        if expr.authorization:
            parts.append(f"AUTHORIZATION {self.format_identifier(expr.authorization)}")
        return " ".join(parts), ()

    def supports_drop_schema(self) -> bool:
        """Whether DROP SCHEMA is supported.

        Defaults to False.
        """
        return False

    def supports_schema_if_exists(self) -> bool:
        """Whether DROP SCHEMA IF EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_schema_cascade(self) -> bool:
        """Whether DROP SCHEMA CASCADE is supported.

        Defaults to False.
        """
        return False

    def supports_schema_restrict(self) -> bool:
        """Whether DROP SCHEMA RESTRICT is supported.

        Defaults to False.
        """
        return False

    def validate_drop_schema_supported(self, expr: "DropSchemaStatement") -> bool:
        """One check: DROP SCHEMA is supported. Returns True or raises."""
        if not self.supports_drop_schema():
            raise UnsupportedFeatureError(
                self.name, "DROP SCHEMA", f"{self.name} does not support DROP SCHEMA."
            )
        return True

    def validate_drop_schema_if_exists_supported(self, expr: "DropSchemaStatement") -> bool:
        """One check: DROP SCHEMA IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_schema_if_exists():
            raise UnsupportedFeatureError(
                self.name,
                "DROP SCHEMA IF EXISTS",
                f"{self.name} does not support DROP SCHEMA IF EXISTS.",
            )
        return True

    def validate_drop_schema_cascade_supported(self, expr: "DropSchemaStatement") -> bool:
        """One check: DROP SCHEMA CASCADE is supported. Returns True or raises."""
        if expr.cascade and not self.supports_schema_cascade():
            raise UnsupportedFeatureError(
                self.name,
                "DROP SCHEMA CASCADE",
                f"{self.name} does not support DROP SCHEMA CASCADE.",
            )
        return True

    def validate_drop_schema_restrict_supported(self, expr: "DropSchemaStatement") -> bool:
        """One check: DROP SCHEMA RESTRICT is supported. Returns True or raises."""
        if expr.restrict and not self.supports_schema_restrict():
            raise UnsupportedFeatureError(
                self.name,
                "DROP SCHEMA RESTRICT",
                f"{self.name} does not support DROP SCHEMA RESTRICT.",
            )
        return True

    def format_drop_schema_statement(self, expr: "DropSchemaStatement") -> Tuple[str, tuple]:
        """Format DROP SCHEMA statement per SQL standard.

        Args:
            expr: DropSchemaStatement carrying the schema name, optional
                ``if_exists`` flag, and optional ``cascade`` flag.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``DropSchemaStatement.schema`` is not a Schema. Another
            object kind would have had its own name formatted as the schema's.
            UnsupportedFeatureError: If the dialect does not support
                DROP SCHEMA or specific clauses.
        """
        if not isinstance(expr.schema, Schema):
            raise TypeError(
                f"DropSchemaStatement.schema must be a Schema, " f"got {type(expr.schema).__name__}"
            )
        self.validate_drop_schema_supported(expr)
        self.validate_drop_schema_if_exists_supported(expr)
        self.validate_drop_schema_cascade_supported(expr)
        self.validate_drop_schema_restrict_supported(expr)
        parts = ["DROP SCHEMA"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.schema.to_sql()[0])
        if expr.cascade:
            parts.append("CASCADE")
        elif expr.restrict:
            parts.append("RESTRICT")
        return " ".join(parts), ()
