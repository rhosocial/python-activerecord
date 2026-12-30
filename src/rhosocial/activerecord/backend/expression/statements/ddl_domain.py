# src/rhosocial/activerecord/backend/expression/statements/ddl_domain.py
"""Domain DDL expression nodes."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, List, Optional, Sequence, TYPE_CHECKING

from ..bases.bases import BaseExpression, SQLPredicate, SQLValue
from ..bases.mixins import (
    ComparisonMixin,
    StringPatternPredicateMixin,
    TypeCastingMixin,
)
from rhosocial.activerecord.backend.expression.objects.qualified_identifier import (
    QualifiedIdentifier,
)
from rhosocial.activerecord.backend.expression.objects.type_ import Domain
from rhosocial.activerecord.backend.expression.types._base import DataType
from .ddl_table import DefaultValueClause
from .executable import DDLStatement

if TYPE_CHECKING:
    from ...dialect import SQLDialectBase


def _validate_name(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")


def _normalize_default(dialect: "SQLDialectBase", value: Any) -> DefaultValueClause:
    if isinstance(value, DefaultValueClause):
        return value
    return DefaultValueClause(dialect, value)


class DomainNullability(str, Enum):
    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__
    """Nullability declaration for a domain."""

    UNSPECIFIED = "UNSPECIFIED"
    NULLABLE = "NULL"
    NOT_NULL = "NOT NULL"


class DomainValueExpression(
    ComparisonMixin,
    StringPatternPredicateMixin,
    TypeCastingMixin,
    SQLValue,
):
    """The ``VALUE`` expression available inside a domain check."""

    @property
    def format_method(self) -> str:
        return "format_domain_value_expression"


class DomainCheckConstraint(BaseExpression):
    """A domain ``CHECK`` constraint with an optional constraint name.

    A CHECK position accepts no bind parameters, so the class declares
    the literals are marked inline; the dialect formats the condition inline-only
    and refuses any residual bind value.
    """


    @property
    def format_method(self) -> str:
        return "format_domain_check_constraint"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        condition: SQLPredicate,
        *,
        name: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        if not isinstance(condition, SQLPredicate):
            raise TypeError(
                f"condition must be a SQLPredicate instance, got {type(condition).__name__}"
            )
        if name is not None:
            _validate_name(name, "name")
        self.condition = condition
        self.name = name

    @property
    def check_condition(self) -> SQLPredicate:
        return self.condition


class DomainAlterAction(BaseExpression, ABC):
    """Base class for one ALTER DOMAIN action."""

    @property
    @abstractmethod
    def action_kind(self) -> str:
        """Stable kind name used by dialect capability dispatch."""

    @property
    def format_method(self) -> str:
        return "format_domain_alter_action"


class SetDomainDefaultAction(DomainAlterAction):
    """Set a domain default value."""

    action_kind = "set_default"

    def __init__(self, dialect: "SQLDialectBase", default: Any) -> None:
        super().__init__(dialect)
        self.default = _normalize_default(dialect, default)

    @property
    def value(self) -> BaseExpression:
        return self.default


class DropDomainDefaultAction(DomainAlterAction):
    """Remove a domain default value."""

    action_kind = "drop_default"

    def __init__(self, dialect: "SQLDialectBase") -> None:
        super().__init__(dialect)


class SetDomainNotNullAction(DomainAlterAction):
    """Make a domain non-nullable."""

    action_kind = "set_not_null"

    def __init__(self, dialect: "SQLDialectBase") -> None:
        super().__init__(dialect)
        self.nullability = DomainNullability.NOT_NULL


class DropDomainNotNullAction(DomainAlterAction):
    """Make a domain nullable."""

    action_kind = "drop_not_null"

    def __init__(self, dialect: "SQLDialectBase") -> None:
        super().__init__(dialect)
        self.nullability = DomainNullability.NULLABLE


class AddDomainCheckAction(DomainAlterAction):
    """Add a check constraint to a domain."""

    action_kind = "add_check"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        check: DomainCheckConstraint,
    ) -> None:
        super().__init__(dialect)
        if isinstance(check, SQLPredicate):
            check = DomainCheckConstraint(dialect, check)
        # A predicate is widened here -- that is normalisation. Whether the
        # result is a constraint at all is judged by check_renderable(), so a
        # node read back from an artifact always creates.
        self.check = check

    def check_renderable(self) -> None:
        if not isinstance(self.check, DomainCheckConstraint):
            raise TypeError(
                f"{type(self).__name__}.check must be a DomainCheckConstraint "
                f"instance, got {type(self.check).__name__}"
            )


class DropDomainCheckAction(DomainAlterAction):
    """Drop a named or unnamed domain check constraint."""

    action_kind = "drop_check"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        *,
        name: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        if name is not None:
            _validate_name(name, "name")
        self.name = name


class RenameDomainAction(DomainAlterAction):
    """Rename a domain."""

    action_kind = "rename"

    def __init__(self, dialect: "SQLDialectBase", new_name: str) -> None:
        super().__init__(dialect)
        _validate_name(new_name, "new_name")
        self.new_name = new_name


class CreateDomainStatement(DDLStatement):
    """Expression for ``CREATE DOMAIN``."""

    def __init__(
        self,
        dialect: "SQLDialectBase",
        domain: "Domain",
        data_type: DataType,
        *,
        default: Any = None,
        nullability: DomainNullability = DomainNullability.UNSPECIFIED,
        checks: Optional[Sequence[DomainCheckConstraint]] = None,
        collation: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        if not isinstance(data_type, DataType):
            raise TypeError(
                f"data_type must be a DataType instance, got {type(data_type).__name__}"
            )
        if default is not None:
            default = _normalize_default(dialect, default)
        if isinstance(nullability, str):
            try:
                nullability = DomainNullability(nullability)
            except ValueError as exc:
                raise ValueError(f"Invalid domain nullability: {nullability!r}") from exc
        if not isinstance(nullability, DomainNullability):
            raise TypeError(
                f"nullability must be a DomainNullability instance, got "
                f"{type(nullability).__name__}"
            )
        if collation is not None:
            _validate_name(collation, "collation")
            # A collation is a schema-qualified object at most (PostgreSQL's
            # ``schema.collation``); the parts are read here, where the value
            # arrives, so the formatter formats a structural carrier instead
            # of re-parsing a dotted string.
            collation_parts = collation.split(".")
            if any(not part.strip() for part in collation_parts):
                raise ValueError("collation must contain non-empty identifier segments")
            if len(collation_parts) > 2:
                raise ValueError(
                    f"collation must be a name or a schema-qualified name, got {collation!r}"
                )
            if len(collation_parts) == 2:
                collation_identifier = QualifiedIdentifier(
                    dialect, schema=collation_parts[0], name=collation_parts[1]
                )
            else:
                collation_identifier = QualifiedIdentifier(dialect, name=collation_parts[0])
        else:
            collation_identifier = None
        check_items: List[Any]
        if checks is None:
            check_items = []
        elif isinstance(checks, (DomainCheckConstraint, SQLPredicate)):
            check_items = [checks]
        else:
            check_items = list(checks)
        normalized_checks: List[DomainCheckConstraint] = []
        for check in check_items:
            if isinstance(check, SQLPredicate):
                check = DomainCheckConstraint(dialect, check)
            normalized_checks.append(check)
        self.domain = domain
        self.data_type = data_type
        self.default = default
        self.nullability = nullability
        self.checks = normalized_checks
        self.collation = collation
        self.collation_identifier = collation_identifier

    @property
    def name(self) -> str:
        return self.domain.name

    @property
    def default_value(self) -> Optional[BaseExpression]:
        return self.default

    @property
    def format_method(self) -> str:
        return "format_create_domain_statement"


class AlterDomainStatement(DDLStatement):
    """One ``ALTER DOMAIN`` statement carrying exactly one action.

    One expression formats one statement, and that statement carries one action;
    a caller with several changes creates one statement per action and orders
    them itself.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        domain: "Domain",
        action: DomainAlterAction,
    ) -> None:
        super().__init__(dialect)
        self.domain = domain
        self.action = action

    @property
    def name(self) -> str:
        return self.domain.name

    @property
    def format_method(self) -> str:
        return "format_alter_domain_statement"


class DropDomainStatement(DDLStatement):
    """Expression for ``DROP DOMAIN``."""

    def __init__(
        self,
        dialect: "SQLDialectBase",
        domain: "Domain",
    ) -> None:
        super().__init__(dialect)
        self.domain = domain

    @property
    def name(self) -> str:
        return self.domain.name

    @property
    def format_method(self) -> str:
        return "format_drop_domain_statement"


__all__ = [
    "DomainNullability",
    "DomainValueExpression",
    "DomainCheckConstraint",
    "DomainAlterAction",
    "SetDomainDefaultAction",
    "DropDomainDefaultAction",
    "SetDomainNotNullAction",
    "DropDomainNotNullAction",
    "AddDomainCheckAction",
    "DropDomainCheckAction",
    "RenameDomainAction",
    "CreateDomainStatement",
    "AlterDomainStatement",
    "DropDomainStatement",
]
