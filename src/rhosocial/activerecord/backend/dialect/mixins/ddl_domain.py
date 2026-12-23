# src/rhosocial/activerecord/backend/dialect/mixins/ddl_domain.py
"""Domain DDL: the capability switches, validators, and formatters of one domain."""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Domain
from rhosocial.activerecord.backend.expression.statements import (
    DomainAlterAction,
    DomainCheckConstraint,
    DomainNullability,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        AlterDomainStatement,
        CreateDomainStatement,
        DomainValueExpression,
        DropDomainStatement,
    )


class DomainMixin:
    __capability_kind__ = "container"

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

    def validate_create_domain_multiple_checks_supported(
        self, expr: "CreateDomainStatement"
    ) -> bool:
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

    def validate_domain_check_constraint_domains_supported(
        self, expr: "DomainCheckConstraint"
    ) -> bool:
        """One check: domain objects exist for a CHECK constraint. Returns True or raises."""
        if not self.supports_domains():
            raise UnsupportedFeatureError(self.name, "DOMAIN CHECK")
        return True

    def validate_domain_check_constraint_checks_supported(
        self, expr: "DomainCheckConstraint"
    ) -> bool:
        """One check: domain CHECK constraints are supported here. Returns True or raises."""
        if not self.supports_domain_checks():
            raise UnsupportedFeatureError(self.name, "DOMAIN CHECK")
        return True

    def validate_domain_check_constraint_named_supported(
        self, expr: "DomainCheckConstraint"
    ) -> bool:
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
            collation_sql = ".".join(self.format_identifier(part) for part in collation_parts)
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
            sql = f"CONSTRAINT {self.format_identifier(expr.name)} " f"CHECK ({condition_sql})"
        return sql, tuple(condition_params)

    def supports_alter_domain(self) -> bool:
        """Whether ALTER DOMAIN is supported."""
        return self.supports_domains()

    def supports_unnamed_domain_check_drop(self) -> bool:
        """Whether an unnamed domain CHECK can be dropped."""
        return False

    def validate_alter_domain_supported(self, expr: "AlterDomainStatement") -> bool:
        """One check: ALTER DOMAIN is supported. Returns True or raises."""
        if not self.supports_domains() or not self.supports_alter_domain():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN")
        return True

    def validate_domain_alter_action_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: ALTER DOMAIN actions are supported. Returns True or raises."""
        if not self.supports_domains() or not self.supports_alter_domain():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN action")
        return True

    def validate_domain_set_default_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: DOMAIN SET DEFAULT is supported. Returns True or raises."""
        if not self.supports_domain_default():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN SET DEFAULT")
        return True

    def validate_domain_drop_default_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: DOMAIN DROP DEFAULT is supported. Returns True or raises."""
        if not self.supports_domain_default():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN DROP DEFAULT")
        return True

    def validate_domain_set_not_null_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: DOMAIN SET NOT NULL is supported. Returns True or raises."""
        if not self.supports_domain_not_null():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN SET NOT NULL")
        return True

    def validate_domain_drop_not_null_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: DOMAIN DROP NOT NULL is supported. Returns True or raises."""
        if not self.supports_domain_not_null():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN DROP NOT NULL")
        return True

    def validate_domain_checks_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: DOMAIN CHECK drops are supported. Returns True or raises."""
        if not self.supports_domain_checks():
            raise UnsupportedFeatureError(self.name, "ALTER DOMAIN DROP CHECK")
        return True

    def validate_unnamed_domain_check_drop_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: unnamed DOMAIN CHECK drop is supported. Returns True or raises."""
        if not self.supports_unnamed_domain_check_drop():
            raise UnsupportedFeatureError(self.name, "unnamed DOMAIN CHECK drop")
        return True

    def validate_named_domain_checks_supported(self, expr: "DomainAlterAction") -> bool:
        """One check: named DOMAIN CHECK drop is supported. Returns True or raises."""
        if not self.supports_named_domain_checks():
            raise UnsupportedFeatureError(self.name, "named DOMAIN CHECK drop")
        return True

    def format_alter_domain_statement(
        self,
        expr: "AlterDomainStatement",
    ) -> Tuple[str, tuple]:
        """Format a standard ALTER DOMAIN statement carrying one action.

        One expression renders one statement, and that statement carries one
        action; a caller with several changes builds one statement per action
        and orders them itself.

        Raises:
            TypeError: ``AlterDomainStatement.domain`` is not a Domain. Another
            object kind would have had its own name rendered as the domain's.
            TypeError: ``AlterDomainStatement.action`` is not an implementation
            of DomainAlterAction. Another kind has no action clause to dispatch
            on, so nothing would be rendered for it.
        """
        if not isinstance(expr.domain, Domain):
            raise TypeError(
                f"AlterDomainStatement.domain must be a Domain, "
                f"got {type(expr.domain).__name__}"
            )

        # DomainAlterAction is an abstract base and cannot be instantiated, so
        # this reports that the entry is not an implementation of it
        # rather than naming a concrete type.
        if not isinstance(expr.action, DomainAlterAction):
            raise TypeError(
                f"AlterDomainStatement.action must be a DomainAlterAction implementation, "
                f"got {type(expr.action).__name__}"
            )
        self.validate_alter_domain_supported(expr)
        action_sql, action_params = expr.action.to_sql()
        return (
            f"ALTER DOMAIN {expr.domain.to_sql()[0]} {action_sql}",
            tuple(action_params),
        )

    def format_domain_alter_action(
        self,
        expr: "DomainAlterAction",
    ) -> Tuple[str, tuple]:
        """Format one standard ALTER DOMAIN action."""
        from ...expression.statements.ddl_domain import (
            AddDomainCheckAction,
            DropDomainCheckAction,
            DropDomainDefaultAction,
            DropDomainNotNullAction,
            RenameDomainAction,
            SetDomainDefaultAction,
            SetDomainNotNullAction,
        )

        self.validate_domain_alter_action_supported(expr)
        if isinstance(expr, SetDomainDefaultAction):
            self.validate_domain_set_default_supported(expr)
            value_sql, params = expr.default.to_sql()
            if params:
                raise ValueError("ALTER DOMAIN DEFAULT must render without bind parameters")
            return f"SET DEFAULT {value_sql}", ()
        if isinstance(expr, DropDomainDefaultAction):
            self.validate_domain_drop_default_supported(expr)
            return "DROP DEFAULT", ()
        if isinstance(expr, SetDomainNotNullAction):
            self.validate_domain_set_not_null_supported(expr)
            return "SET NOT NULL", ()
        if isinstance(expr, DropDomainNotNullAction):
            self.validate_domain_drop_not_null_supported(expr)
            return "DROP NOT NULL", ()
        if isinstance(expr, AddDomainCheckAction):
            check_sql, params = expr.check.to_sql()
            return f"ADD {check_sql}", tuple(params)
        if isinstance(expr, DropDomainCheckAction):
            self.validate_domain_checks_supported(expr)
            if expr.name is None:
                self.validate_unnamed_domain_check_drop_supported(expr)
                return "DROP CONSTRAINT", ()
            self.validate_named_domain_checks_supported(expr)
            return f"DROP CONSTRAINT {self.format_identifier(expr.name)}", ()
        if isinstance(expr, RenameDomainAction):
            return f"RENAME TO {self.format_identifier(expr.new_name)}", ()
        raise UnsupportedFeatureError(
            self.name,
            f"ALTER DOMAIN action {expr.action_kind}",
        )

    def supports_drop_domain(self) -> bool:
        """Whether DROP DOMAIN is supported."""
        return self.supports_domains()

    def supports_drop_domain_if_exists(self) -> bool:
        """Whether DROP DOMAIN IF EXISTS is supported."""
        return False

    def supports_drop_domain_cascade(self) -> bool:
        """Whether DROP DOMAIN CASCADE is supported."""
        return False

    def supports_drop_domain_restrict(self) -> bool:
        """Whether DROP DOMAIN RESTRICT is supported."""
        return False

    def validate_drop_domain_supported(self, expr: "DropDomainStatement") -> bool:
        """One check: DROP DOMAIN is supported. Returns True or raises."""
        if not self.supports_domains() or not self.supports_drop_domain():
            raise UnsupportedFeatureError(self.name, "DROP DOMAIN")
        return True

    def format_drop_domain_statement(
        self,
        expr: "DropDomainStatement",
    ) -> Tuple[str, tuple]:
        """Format a standard DROP DOMAIN statement.

        Raises:
            TypeError: ``DropDomainStatement.domain`` is not a Domain. Another
            object kind would have had its own name rendered as the domain's.
        """
        if not isinstance(expr.domain, Domain):
            raise TypeError(
                f"DropDomainStatement.domain must be a Domain, " f"got {type(expr.domain).__name__}"
            )
        self.validate_drop_domain_supported(expr)
        return f"DROP DOMAIN {expr.domain.to_sql()[0]}", ()
