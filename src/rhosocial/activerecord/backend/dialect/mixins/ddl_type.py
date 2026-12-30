# src/rhosocial/activerecord/backend/dialect/mixins/ddl_type.py
"""Type DDL: one domain's capability switches, validators and formatters."""

from typing import Tuple, Type as TypingType, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Type
from rhosocial.activerecord.backend.expression.statements import (
    TypeAlterAction,
    TypeDefinition,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        AlterTypeStatement,
        CreateTypeStatement,
        DropTypeStatement,
    )


class TypeMixin:
    __capability_kind__ = "container"

    def supports_type_objects(self) -> bool:
        """Whether user-defined type objects are supported."""
        return False

    def supports_create_type(self) -> bool:
        """Whether CREATE TYPE is supported."""
        return False

    def supports_create_type_if_not_exists(self) -> bool:
        """Whether CREATE TYPE IF NOT EXISTS is supported."""
        return False

    def supports_create_type_or_replace(self) -> bool:
        """Whether CREATE OR REPLACE TYPE is supported."""
        return False

    def validate_create_type_objects_supported(self, expr: "CreateTypeStatement") -> bool:
        """One check: user-defined type objects exist. Returns True or raises."""
        if not self.supports_type_objects():
            raise UnsupportedFeatureError(self.name, "CREATE TYPE")
        return True

    def validate_create_type_supported(self, expr: "CreateTypeStatement") -> bool:
        """One check: CREATE TYPE is supported. Returns True or raises."""
        if not self.supports_create_type():
            raise UnsupportedFeatureError(self.name, "CREATE TYPE")
        return True

    def validate_create_type_if_not_exists_supported(self, expr: "CreateTypeStatement") -> bool:
        """One check: CREATE TYPE IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_create_type_if_not_exists():
            raise UnsupportedFeatureError(self.name, "CREATE TYPE IF NOT EXISTS")
        return True

    def validate_create_type_or_replace_supported(self, expr: "CreateTypeStatement") -> bool:
        """One check: CREATE OR REPLACE TYPE is supported. Returns True or raises."""
        if expr.or_replace and not self.supports_create_type_or_replace():
            raise UnsupportedFeatureError(self.name, "CREATE OR REPLACE TYPE")
        return True

    def format_create_type_statement(
        self,
        expr: "CreateTypeStatement",
    ) -> Tuple[str, tuple]:
        """Format a CREATE TYPE statement.

        Raises:
            TypeError: ``CreateTypeStatement.type`` is not a Type. Another object
            kind would have had its own name formatted as the type's.
            TypeError: ``CreateTypeStatement.definition`` is not an implementation
            of TypeDefinition. Without a definition there is no body to format, so
            the statement would name a type and stop.
        """
        if not isinstance(expr.type, Type):
            raise TypeError(
                f"CreateTypeStatement.type must be a Type, " f"got {type(expr.type).__name__}"
            )

        # TypeDefinition is an abstract base and cannot be instantiated, so this
        # reports that the slot does not hold an implementation of it
        # rather than naming a concrete type.
        if not isinstance(expr.definition, TypeDefinition):
            raise TypeError(
                f"CreateTypeStatement.definition must be a TypeDefinition, "
                f"got {type(expr.definition).__name__}"
            )
        self.validate_create_type_objects_supported(expr)
        self.validate_create_type_supported(expr)
        self.validate_create_type_if_not_exists_supported(expr)
        self.validate_create_type_or_replace_supported(expr)
        if not issubclass(type(expr.definition), self.supported_type_definitions()):
            raise UnsupportedFeatureError(
                self.name,
                f"TYPE definition {expr.definition.definition_kind}",
            )
        definition_sql, definition_params = expr.definition.to_sql()
        name_sql = expr.type.to_sql()[0]
        parts = ["CREATE"]
        if expr.or_replace:
            parts.append("OR REPLACE")
        parts.append("TYPE")
        if expr.if_not_exists:
            parts.append("IF NOT EXISTS")
        parts.extend((name_sql, definition_sql))
        return " ".join(parts), tuple(definition_params)

    def format_type_definition(
        self,
        expr: "TypeDefinition",
    ) -> Tuple[str, tuple]:
        """Reject TYPE definitions until a backend supplies a grammar."""
        raise UnsupportedFeatureError(
            self.name,
            f"TYPE definition {expr.definition_kind}",
        )

    def supported_type_definitions(self) -> Tuple[TypingType["TypeDefinition"], ...]:
        """Return the concrete type-definition classes this dialect formats."""
        return ()

    def supports_alter_type(self) -> bool:
        """Whether ALTER TYPE is supported."""
        return False

    def supports_alter_type_if_exists(self) -> bool:
        """Whether ALTER TYPE IF EXISTS is supported."""
        return False

    def validate_alter_type_supported(self, expr: "AlterTypeStatement") -> bool:
        """One check: ALTER TYPE is supported. Returns True or raises."""
        if not self.supports_type_objects() or not self.supports_alter_type():
            raise UnsupportedFeatureError(self.name, "ALTER TYPE")
        return True

    def validate_alter_type_if_exists_supported(self, expr: "AlterTypeStatement") -> bool:
        """One check: ALTER TYPE IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_alter_type_if_exists():
            raise UnsupportedFeatureError(self.name, "ALTER TYPE IF EXISTS")
        return True

    def format_alter_type_statement(
        self,
        expr: "AlterTypeStatement",
    ) -> Tuple[str, tuple]:
        """Format an ALTER TYPE statement carrying one action.

        One expression formats one statement, and that statement carries one
        action; a caller with several changes creates one statement per action
        and orders them itself.

        Raises:
            TypeError: ``AlterTypeStatement.type`` is not a Type. Another object
            kind would have had its own name formatted as the type's.
            TypeError: ``AlterTypeStatement.action`` is not an implementation
            of TypeAlterAction. Another kind has no action clause to dispatch
            on, so nothing would be formatted for it.
        """
        if not isinstance(expr.type, Type):
            raise TypeError(
                f"AlterTypeStatement.type must be a Type, " f"got {type(expr.type).__name__}"
            )

        # TypeAlterAction is an abstract base and cannot be instantiated, so
        # this reports that the entry is not an implementation of it
        # rather than naming a concrete type.
        if not isinstance(expr.action, TypeAlterAction):
            raise TypeError(
                f"AlterTypeStatement.action must be a TypeAlterAction implementation, "
                f"got {type(expr.action).__name__}"
            )
        self.validate_alter_type_supported(expr)
        self.validate_alter_type_if_exists_supported(expr)
        action_sql, action_params = expr.action.to_sql()
        name_sql = expr.type.to_sql()[0]
        parts = ["ALTER TYPE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(name_sql)
        parts.append(action_sql)
        return " ".join(parts), tuple(action_params)

    def format_type_alter_action(
        self,
        expr: "TypeAlterAction",
    ) -> Tuple[str, tuple]:
        """Reject ALTER TYPE actions until a backend supplies a grammar."""
        raise UnsupportedFeatureError(
            self.name,
            f"ALTER TYPE action {expr.action_kind}",
        )

    def supports_drop_type(self) -> bool:
        """Whether DROP TYPE is supported."""
        return False

    def supports_drop_type_if_exists(self) -> bool:
        """Whether DROP TYPE IF EXISTS is supported."""
        return False

    def validate_drop_type_supported(self, expr: "DropTypeStatement") -> bool:
        """One check: DROP TYPE is supported. Returns True or raises."""
        if not self.supports_type_objects() or not self.supports_drop_type():
            raise UnsupportedFeatureError(self.name, "DROP TYPE")
        return True

    def validate_drop_type_if_exists_supported(self, expr: "DropTypeStatement") -> bool:
        """One check: DROP TYPE IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_drop_type_if_exists():
            raise UnsupportedFeatureError(self.name, "DROP TYPE IF EXISTS")
        return True

    def format_drop_type_statement(
        self,
        expr: "DropTypeStatement",
    ) -> Tuple[str, tuple]:
        """Format a DROP TYPE statement.

        Raises:
            TypeError: ``DropTypeStatement.type`` is not a Type. Another object
            kind would have had its own name formatted as the type's.
        """
        if not isinstance(expr.type, Type):
            raise TypeError(
                f"DropTypeStatement.type must be a Type, " f"got {type(expr.type).__name__}"
            )
        self.validate_drop_type_supported(expr)
        self.validate_drop_type_if_exists_supported(expr)
        name_sql = expr.type.to_sql()[0]
        parts = ["DROP TYPE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(name_sql)
        return " ".join(parts), ()
