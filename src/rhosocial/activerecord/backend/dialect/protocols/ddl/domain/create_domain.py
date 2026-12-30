# src/rhosocial/activerecord/backend/dialect/protocols/ddl/domain/create_domain.py
"""
CreateDomainSupport.

``CREATE DOMAIN`` -- declare a type created from another type plus constraints.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        CreateDomainStatement,
        DomainCheckConstraint,
        DomainValueExpression,
    )


@runtime_checkable
class CreateDomainSupport(Protocol):
    """``CREATE DOMAIN`` -- declare a type created from another type plus constraints.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    def supports_domains(self) -> bool:
        """Whether the engine accepts the form ``domains``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_domain(self) -> bool:
        """Whether the engine accepts the form ``create_domain``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_domain_default(self) -> bool:
        """Whether the engine accepts the form ``domain_default``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_domain_nullable(self) -> bool:
        """Whether a ``DOMAIN NULL`` declaration is supported."""
        ...  # pragma: no cover

    def supports_domain_not_null(self) -> bool:
        """Whether a ``DOMAIN NOT NULL`` declaration is supported."""
        ...  # pragma: no cover

    def supports_domain_checks(self) -> bool:
        """Whether the engine accepts the form ``domain_checks``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_named_domain_checks(self) -> bool:
        """Whether the engine accepts the form ``named_domain_checks``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_multiple_domain_checks(self) -> bool:
        """Whether the engine accepts the form ``multiple_domain_checks``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_domain_collation(self) -> bool:
        """Whether the engine accepts the form ``domain_collation``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_create_domain_domains_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain objects exist. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: CREATE DOMAIN is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_collation_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain COLLATE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_default_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain DEFAULT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain CHECK constraints are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_named_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: named domain CHECK constraints are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_multiple_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: multiple domain CHECK constraints are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_nullable_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: DOMAIN NULL is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_domain_not_null_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: DOMAIN NOT NULL is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_domain_value_supported(self, expr: "DomainValueExpression") -> bool:
        """One check: domain VALUE references are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_domain_check_constraint_domains_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: domain objects exist for a CHECK constraint. Returns True or raises."""
        ...  # pragma: no cover

    def validate_domain_check_constraint_checks_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: domain CHECK constraints are supported here. Returns True or raises."""
        ...  # pragma: no cover

    def validate_domain_check_constraint_named_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: a named domain CHECK is supported here. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_domain_statement(self, expr: "CreateDomainStatement") -> Tuple[str, tuple]:
        """Format a :class:`~....expression.statements.CreateDomainStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover

    def format_domain_value_expression(self, expr: "DomainValueExpression") -> Tuple[str, tuple]:
        """Format a :class:`~....expression.statements.DomainValueExpression`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover

    def format_domain_check_constraint(self, expr: "DomainCheckConstraint") -> Tuple[str, tuple]:
        """Format a :class:`~....expression.statements.DomainCheckConstraint`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
