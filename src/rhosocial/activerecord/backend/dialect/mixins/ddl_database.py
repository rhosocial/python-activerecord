# src/rhosocial/activerecord/backend/dialect/mixins/ddl_database.py
"""Database DDL: the capability switches, validators, and formatters of one domain.

CREATE, ALTER and DROP DATABASE live here as one functional domain rather than as
three per-statement modules. The group is the domain, so the switch that answers
"does this dialect have a database concept at all" -- ``supports_database`` -- is
the group's master gate, and the per-verb switches beside it are members of it.
"""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Database

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import CreateDatabaseStatement, DropDatabaseStatement
    from ...expression.statements.ddl_database import AlterDatabaseStatement


class DatabaseMixin:
    __capability_kind__ = "container"

    def supports_database(self) -> bool:
        """Whether the backend has a DATABASE concept at all.

        Defaults to False. SQLite, Firebird, BigQuery return False.
        """
        return False

    def supports_create_database(self) -> bool:
        """Whether CREATE DATABASE is supported. Defaults to False."""
        return False

    def supports_drop_database(self) -> bool:
        """Whether DROP DATABASE is supported. Defaults to False."""
        return False

    def supports_alter_database(self) -> bool:
        """Whether ALTER DATABASE is supported. Defaults to False."""
        return False

    def supports_database_if_not_exists(self) -> bool:
        """Whether CREATE DATABASE IF NOT EXISTS is supported. Defaults to False."""
        return False

    def supports_database_if_exists(self) -> bool:
        """Whether DROP DATABASE IF EXISTS is supported. Defaults to False."""
        return False

    def supports_database_force_drop(self) -> bool:
        """Whether FORCE / WITH (FORCE) drop is supported. Defaults to False."""
        return False

    def supports_undrop_database(self) -> bool:
        """Whether UNDROP DATABASE is supported. Defaults to False."""
        return False

    def supports_database_owner(self) -> bool:
        """Whether OWNER/AUTHORIZATION clause is supported. Defaults to False."""
        return False

    def supports_database_encoding(self) -> bool:
        """Whether CHARACTER SET/ENCODING clause is supported. Defaults to False."""
        return False

    def supports_database_collation(self) -> bool:
        """Whether COLLATION clause is supported. Defaults to False."""
        return False

    def supports_database_comment(self) -> bool:
        """Whether COMMENT clause is supported. Defaults to False."""
        return False

    def supports_database_tablespace(self) -> bool:
        """Whether TABLESPACE clause is supported. Defaults to False."""
        return False

    def supports_database_template(self) -> bool:
        """Whether TEMPLATE clause is supported. Defaults to False."""
        return False

    def supports_database_connection_limit(self) -> bool:
        """Whether CONNECTION LIMIT clause is supported. Defaults to False."""
        return False

    def supports_database_or_replace(self) -> bool:
        """Whether CREATE OR REPLACE DATABASE is supported. Defaults to False."""
        return False

    def validate_create_database_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: CREATE DATABASE is supported. Returns True or raises."""
        if not self.supports_create_database():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE",
                f"{self.name} does not support CREATE DATABASE."
            )
        return True

    def validate_create_database_if_not_exists_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: CREATE DATABASE IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_database_if_not_exists():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE IF NOT EXISTS",
                f"{self.name} does not support CREATE DATABASE IF NOT EXISTS."
            )
        return True

    def validate_create_database_or_replace_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: CREATE OR REPLACE DATABASE is supported. Returns True or raises."""
        if expr.or_replace and not self.supports_database_or_replace():
            raise UnsupportedFeatureError(
                self.name, "CREATE OR REPLACE DATABASE",
                f"{self.name} does not support CREATE OR REPLACE DATABASE."
            )
        return True

    def validate_create_database_owner_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the OWNER clause is supported. Returns True or raises."""
        if expr.owner and not self.supports_database_owner():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE OWNER",
                f"{self.name} does not support OWNER clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_encoding_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: the ENCODING clause is supported. Returns True or raises."""
        if expr.encoding and not self.supports_database_encoding():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE ENCODING",
                f"{self.name} does not support ENCODING clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_collation_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: the COLLATION clause is supported. Returns True or raises."""
        if expr.collation and not self.supports_database_collation():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE COLLATION",
                f"{self.name} does not support COLLATION clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_comment_supported(self, expr: "CreateDatabaseStatement") -> bool:
        """One check: the COMMENT clause is supported. Returns True or raises."""
        if expr.comment and not self.supports_database_comment():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE COMMENT",
                f"{self.name} does not support COMMENT clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_tablespace_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: the TABLESPACE clause is supported. Returns True or raises."""
        if expr.tablespace and not self.supports_database_tablespace():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE TABLESPACE",
                f"{self.name} does not support TABLESPACE clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_template_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: the TEMPLATE clause is supported. Returns True or raises."""
        if expr.template and not self.supports_database_template():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE TEMPLATE",
                f"{self.name} does not support TEMPLATE clause for CREATE DATABASE."
            )
        return True

    def validate_create_database_connection_limit_supported(
        self, expr: "CreateDatabaseStatement"
    ) -> bool:
        """One check: the CONNECTION LIMIT clause is supported. Returns True or raises."""
        if expr.connection_limit is not None and not self.supports_database_connection_limit():
            raise UnsupportedFeatureError(
                self.name, "CREATE DATABASE CONNECTION LIMIT",
                f"{self.name} does not support CONNECTION LIMIT clause for CREATE DATABASE."
            )
        return True

    def format_create_database_statement(
            self, expr: "CreateDatabaseStatement"
        ) -> Tuple[str, tuple]:
            """Format a CREATE DATABASE statement.

            Raises:
                TypeError: ``CreateDatabaseStatement.database`` is not a Database.
                Another object kind would have had its own name formatted as the
                database's.
                UnsupportedFeatureError: If the dialect does not support
                    CREATE DATABASE or specific clauses.
            """
            if not isinstance(expr.database, Database):
                raise TypeError(
                    f"CreateDatabaseStatement.database must be a Database, "
                    f"got {type(expr.database).__name__}"
                )
            self.validate_create_database_supported(expr)
            self.validate_create_database_if_not_exists_supported(expr)
            self.validate_create_database_or_replace_supported(expr)
            self.validate_create_database_owner_supported(expr)
            self.validate_create_database_encoding_supported(expr)
            self.validate_create_database_collation_supported(expr)
            self.validate_create_database_comment_supported(expr)
            self.validate_create_database_tablespace_supported(expr)
            self.validate_create_database_template_supported(expr)
            self.validate_create_database_connection_limit_supported(expr)

            parts = ["CREATE"]
            if expr.or_replace:
                parts.append("OR REPLACE")
            parts.append("DATABASE")
            if expr.if_not_exists:
                parts.append("IF NOT EXISTS")
            parts.append(expr.database.to_sql()[0])

            if expr.encoding:
                parts.append(f"ENCODING = '{expr.encoding}'")
            if expr.collation:
                parts.append(f"LC_COLLATE = '{expr.collation}'")
            if expr.template:
                parts.append(f"TEMPLATE = {self.format_identifier(expr.template)}")
            if expr.owner:
                parts.append(f"OWNER = {self.format_identifier(expr.owner)}")
            if expr.connection_limit is not None:
                parts.append(f"CONNECTION LIMIT = {expr.connection_limit}")
            if expr.tablespace:
                parts.append(f"TABLESPACE = {self.format_identifier(expr.tablespace)}")
            if expr.comment:
                escaped_comment = expr.comment.replace("'", "''")
                parts.append(f"COMMENT = '{escaped_comment}'")

            return " ".join(parts), ()

    def validate_alter_database_supported(self, expr: "AlterDatabaseStatement") -> bool:
            """One check: ALTER DATABASE is supported. Returns True or raises."""
            if not self.supports_alter_database():
                raise UnsupportedFeatureError(
                    self.name, "ALTER DATABASE",
                    f"{self.name} does not support ALTER DATABASE."
                )
            return True

    def format_alter_database_statement(
            self, expr: "AlterDatabaseStatement"
        ) -> Tuple[str, tuple]:
            """Format an ALTER DATABASE statement.

            Raises:
                TypeError: ``AlterDatabaseStatement.database`` is not a Database. A
                table or a view would be named here and the statement would alter it.
                UnsupportedFeatureError: If the dialect does not support
                    ALTER DATABASE.
            """
            if not isinstance(expr.database, Database):
                raise TypeError(
                    f"AlterDatabaseStatement.database must be a Database, "
                    f"got {type(expr.database).__name__}"
                )
            self.validate_alter_database_supported(expr)

            parts = ["ALTER DATABASE"]
            if expr.if_exists:
                parts.append("IF EXISTS")
            parts.append(expr.database.to_sql()[0])

            from ...expression.statements.ddl_database import AlterDatabaseAction
            if expr.action == AlterDatabaseAction.RENAME_TO:
                parts.append(f"RENAME TO {self.format_identifier(expr.target)}")
            elif expr.action == AlterDatabaseAction.OWNER_TO:
                parts.append(f"OWNER TO {self.format_identifier(expr.target)}")
            elif expr.action == AlterDatabaseAction.CHARACTER_SET:
                parts.append(f"CHARACTER SET = '{expr.target}'")
            elif expr.action == AlterDatabaseAction.COLLATION:
                parts.append(f"COLLATE = '{expr.target}'")
            elif expr.action == AlterDatabaseAction.SWAP_WITH:
                parts.append(f"SWAP WITH {self.format_identifier(expr.target)}")
            elif expr.action == AlterDatabaseAction.SET_PROPERTY:
                props = ", ".join(f"{k} = '{v}'" for k, v in expr.properties.items())
                parts.append(f"SET {props}")
            elif expr.action == AlterDatabaseAction.UNSET_PROPERTY:
                props = ", ".join(expr.properties.keys())
                parts.append(f"UNSET {props}")
            elif expr.action == AlterDatabaseAction.ENABLE_REPLICATION:
                parts.append("ENABLE REPLICATION")
            elif expr.action == AlterDatabaseAction.DISABLE_REPLICATION:
                parts.append("DISABLE REPLICATION")
            elif expr.action == AlterDatabaseAction.ENABLE_FAILOVER:
                parts.append("ENABLE FAILOVER")
            elif expr.action == AlterDatabaseAction.DISABLE_FAILOVER:
                parts.append("DISABLE FAILOVER")

            return " ".join(parts), ()

    def validate_drop_database_supported(self, expr: "DropDatabaseStatement") -> bool:
            """One check: DROP DATABASE is supported. Returns True or raises."""
            if not self.supports_drop_database():
                raise UnsupportedFeatureError(
                    self.name, "DROP DATABASE",
                    f"{self.name} does not support DROP DATABASE."
                )
            return True

    def validate_drop_database_if_exists_supported(self, expr: "DropDatabaseStatement") -> bool:
            """One check: DROP DATABASE IF EXISTS is supported. Returns True or raises."""
            if expr.if_exists and not self.supports_database_if_exists():
                raise UnsupportedFeatureError(
                    self.name, "DROP DATABASE IF EXISTS",
                    f"{self.name} does not support DROP DATABASE IF EXISTS."
                )
            return True

    def validate_drop_database_force_supported(self, expr: "DropDatabaseStatement") -> bool:
            """One check: FORCE for DROP DATABASE is supported. Returns True or raises."""
            if expr.force and not self.supports_database_force_drop():
                raise UnsupportedFeatureError(
                    self.name, "DROP DATABASE FORCE",
                    f"{self.name} does not support FORCE for DROP DATABASE."
                )
            return True

    def format_drop_database_statement(
            self, expr: "DropDatabaseStatement"
        ) -> Tuple[str, tuple]:
            """Format a DROP DATABASE statement.

            Raises:
                TypeError: ``DropDatabaseStatement.database`` is not a Database.
                Another object kind would have had its own name formatted as the
                database's.
                UnsupportedFeatureError: If the dialect does not support
                    DROP DATABASE or specific clauses.
            """
            if not isinstance(expr.database, Database):
                raise TypeError(
                    f"DropDatabaseStatement.database must be a Database, "
                    f"got {type(expr.database).__name__}"
                )
            self.validate_drop_database_supported(expr)
            self.validate_drop_database_if_exists_supported(expr)
            self.validate_drop_database_force_supported(expr)

            parts = ["DROP DATABASE"]
            if expr.if_exists:
                parts.append("IF EXISTS")
            parts.append(expr.database.to_sql()[0])
            if expr.force:
                parts.append("WITH (FORCE)")

            return " ".join(parts), ()