# src/rhosocial/activerecord/backend/dialect/mixins/create_domain_mixin.py
"""Per-statement mixin for CreateDomainSupport. Members/order/signature mirror the protocol."""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.expression.objects import Domain
from rhosocial.activerecord.backend.expression.statements import DomainCheckConstraint, DomainNullability
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        CreateDomainStatement,
        DomainCheckConstraint,
        DomainValueExpression,
    )

class CreateDomainMixin:
    def supports_domains(self) -> bool:
            """Whether domain objects are supported."""
            return False

    def supports_create_domain(self) -> bool:
            """Whether CREATE DOMAIN is supported."""
            return self.supports_domains()

    def supports_domain_default(self) -> bool:
            """Whether domain DEFAULT values are supported."""
            return self.supports_domains()

    def supports_domain_nullable(self) -> bool:
            """Whether a ``DOMAIN NULL`` declaration is supported."""
            return self.supports_domains()

    def supports_domain_not_null(self) -> bool:
            """Whether a ``DOMAIN NOT NULL`` declaration is supported."""
            return self.supports_domains()

    def supports_domain_checks(self) -> bool:
            """Whether domain CHECK constraints are supported."""
            return self.supports_domains()

    def supports_named_domain_checks(self) -> bool:
            """Whether named domain CHECK constraints are supported."""
            return False

    def supports_multiple_domain_checks(self) -> bool:
            """Whether a domain may declare multiple CHECK constraints."""
            return False

    def supports_domain_collation(self) -> bool:
            """Whether domain COLLATE clauses are supported."""
            return self.supports_domains()

    def validate_create_domain_domains_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain objects exist. Returns True or raises."""
        if not self.supports_domains():
            raise UnsupportedFeatureError(self.name, "CREATE DOMAIN")
        return True

    def validate_create_domain_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: CREATE DOMAIN is supported. Returns True or raises."""
        if not self.supports_create_domain():
            raise UnsupportedFeatureError(self.name, "CREATE DOMAIN")
        return True

    def validate_create_domain_collation_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain COLLATE is supported. Returns True or raises."""
        if expr.collation is not None and not self.supports_domain_collation():
            raise UnsupportedFeatureError(self.name, "DOMAIN COLLATE")
        return True

    def validate_create_domain_default_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain DEFAULT is supported. Returns True or raises."""
        if expr.default is not None and not self.supports_domain_default():
            raise UnsupportedFeatureError(self.name, "DOMAIN DEFAULT")
        return True

    def validate_create_domain_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: domain CHECK constraints are supported. Returns True or raises."""
        if expr.checks and not self.supports_domain_checks():
            raise UnsupportedFeatureError(self.name, "DOMAIN CHECK")
        return True

    def validate_create_domain_named_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: named domain CHECK constraints are supported. Returns True or raises."""
        if any(check.name is not None for check in expr.checks):
            if not self.supports_named_domain_checks():
                raise UnsupportedFeatureError(self.name, "named DOMAIN CHECK")
        return True

    def validate_create_domain_multiple_checks_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: multiple domain CHECK constraints are supported. Returns True or raises."""
        if len(expr.checks) > 1 and not self.supports_multiple_domain_checks():
            raise UnsupportedFeatureError(
                self.name,
                "multiple domain CHECK constraints",
            )
        return True

    def validate_create_domain_nullable_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: DOMAIN NULL is supported. Returns True or raises."""
        if expr.nullability is DomainNullability.NULLABLE and not self.supports_domain_nullable():
            raise UnsupportedFeatureError(self.name, "DOMAIN NULL")
        return True

    def validate_create_domain_not_null_supported(self, expr: "CreateDomainStatement") -> bool:
        """One check: DOMAIN NOT NULL is supported. Returns True or raises."""
        if expr.nullability is DomainNullability.NOT_NULL and not self.supports_domain_not_null():
            raise UnsupportedFeatureError(self.name, "DOMAIN NOT NULL")
        return True

    def validate_domain_value_supported(self, expr: "DomainValueExpression") -> bool:
        """One check: domain VALUE references are supported. Returns True or raises."""
        if not self.supports_domains():
            raise UnsupportedFeatureError(self.name, "DOMAIN VALUE")
        return True

    def validate_domain_check_constraint_domains_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: domain objects exist for a CHECK constraint. Returns True or raises."""
        if not self.supports_domains():
            raise UnsupportedFeatureError(self.name, "DOMAIN CHECK")
        return True

    def validate_domain_check_constraint_checks_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: domain CHECK constraints are supported here. Returns True or raises."""
        if not self.supports_domain_checks():
            raise UnsupportedFeatureError(self.name, "DOMAIN CHECK")
        return True

    def validate_domain_check_constraint_named_supported(self, expr: "DomainCheckConstraint") -> bool:
        """One check: a named domain CHECK is supported here. Returns True or raises."""
        if expr.name is not None and not self.supports_named_domain_checks():
            raise UnsupportedFeatureError(self.name, "named DOMAIN CHECK")
        return True

    def format_create_domain_statement(
            self,
            expr: "CreateDomainStatement",
        ) -> Tuple[str, tuple]:
            """Format a standard CREATE DOMAIN statement.

            Raises:
                TypeError: ``CreateDomainStatement.domain`` is not a Domain. Another
                object kind would have had its own name rendered as the domain's.
                TypeError: An entry of ``CreateDomainStatement.checks`` is not a
                DomainCheckConstraint. An entry of another kind has no check clause to
                render, so its CHECK would silently disappear.
            """
            if not isinstance(expr.domain, Domain):
                raise TypeError(
                    f"CreateDomainStatement.domain must be a Domain, "
                    f"got {type(expr.domain).__name__}"
                )

            for position, entry in enumerate(expr.checks):
                if not isinstance(entry, DomainCheckConstraint):
                    raise TypeError(
                        f"CreateDomainStatement.checks must hold DomainCheckConstraint instances, "
                        f"got {type(entry).__name__} at position {position}"
                    )
            self.validate_create_domain_domains_supported(expr)
            self.validate_create_domain_supported(expr)
            type_sql, type_params = expr.data_type.to_sql()
            parts = [
                "CREATE DOMAIN",
                expr.domain.to_sql()[0],
                "AS",
                type_sql,
            ]
            params = list(type_params)
            if expr.collation is not None:
                self.validate_create_domain_collation_supported(expr)
                collation_parts = expr.collation.split(".")
                if any(not part.strip() for part in collation_parts):
                    raise ValueError("collation must contain non-empty identifier segments")
                collation_sql = ".".join(
                    self.format_identifier(part) for part in collation_parts
                )
                parts.append(f"COLLATE {collation_sql}")
            if expr.default is not None:
                self.validate_create_domain_default_supported(expr)
                default_sql, default_params = expr.default.to_sql()
                if default_params:
                    raise ValueError("DOMAIN DEFAULT must render without bind parameters")
                parts.append(f"DEFAULT {default_sql}")
            checks = list(expr.checks)
            self.validate_create_domain_checks_supported(expr)
            self.validate_create_domain_named_checks_supported(expr)
            self.validate_create_domain_multiple_checks_supported(expr)
            for check in checks:
                check_sql, check_params = check.to_sql()
                parts.append(check_sql)
                params.extend(check_params)
            if expr.nullability is DomainNullability.NULLABLE:
                self.validate_create_domain_nullable_supported(expr)
                parts.append(expr.nullability.value)
            elif expr.nullability is DomainNullability.NOT_NULL:
                self.validate_create_domain_not_null_supported(expr)
                parts.append(expr.nullability.value)
            return " ".join(parts), tuple(params)

    def format_domain_value_expression(
            self,
            expr: "DomainValueExpression",
        ) -> Tuple[str, tuple]:
            """Format the domain VALUE reference."""
            self.validate_domain_value_supported(expr)
            return "VALUE", ()

    def format_domain_check_constraint(
            self,
            expr: "DomainCheckConstraint",
        ) -> Tuple[str, tuple]:
            """Format a domain CHECK constraint."""
            self.validate_domain_check_constraint_domains_supported(expr)
            self.validate_domain_check_constraint_checks_supported(expr)
            self.validate_domain_check_constraint_named_supported(expr)
            condition_sql, condition_params = expr.condition.to_sql()
            if expr.name is None:
                sql = f"CHECK ({condition_sql})"
            else:
                sql = (
                    f"CONSTRAINT {self.format_identifier(expr.name)} "
                    f"CHECK ({condition_sql})"
                )
            return sql, tuple(condition_params)
