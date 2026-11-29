# src/rhosocial/activerecord/backend/dialect/mixins/alter_domain_mixin.py
"""Per-statement mixin for AlterDomainSupport. Members/order/signature mirror the protocol."""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.expression.objects import Domain
from rhosocial.activerecord.backend.expression.statements import DomainAlterAction
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import AlterDomainStatement


class AlterDomainMixin:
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
