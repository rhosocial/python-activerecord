# src/rhosocial/activerecord/backend/dialect/mixins/drop_view_mixin.py
"""Per-statement mixin for DropViewSupport. Members/order/signature mirror the protocol."""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import View

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import DropViewStatement

class DropViewMixin:
    def supports_drop_view(self) -> bool:
            """Whether DROP VIEW is supported (defaults to True)."""
            return True

    def supports_if_exists_view(self) -> bool:
            """Whether DROP VIEW IF EXISTS is supported (defaults to False)."""
            return False

    def supports_cascade_view(self) -> bool:
            """Whether DROP VIEW CASCADE is supported (defaults to False)."""
            return False

    def supports_restrict_view(self) -> bool:
            """Whether DROP VIEW RESTRICT is supported (defaults to False)."""
            return False

    def validate_drop_view_supported(self, expr: "DropViewStatement") -> bool:
            """One check: DROP VIEW is supported. Returns True or raises."""
            if not self.supports_drop_view():
                raise UnsupportedFeatureError(
                    self.name, "DROP VIEW",
                    f"{self.name} does not support DROP VIEW."
                )
            return True

    def validate_drop_view_if_exists_supported(self, expr: "DropViewStatement") -> bool:
            """One check: DROP VIEW IF EXISTS is supported. Returns True or raises."""
            if expr.if_exists and not self.supports_if_exists_view():
                raise UnsupportedFeatureError(
                    self.name, "DROP VIEW IF EXISTS",
                    f"{self.name} does not support DROP VIEW IF EXISTS."
                )
            return True

    def validate_drop_view_cascade_supported(self, expr: "DropViewStatement") -> bool:
            """One check: DROP VIEW CASCADE is supported. Returns True or raises."""
            if expr.cascade and not self.supports_cascade_view():
                raise UnsupportedFeatureError(
                    self.name, "DROP VIEW CASCADE",
                    f"{self.name} does not support DROP VIEW CASCADE."
                )
            return True

    def validate_drop_view_restrict_supported(self, expr: "DropViewStatement") -> bool:
            """One check: DROP VIEW RESTRICT is supported. Returns True or raises."""
            if expr.restrict and not self.supports_restrict_view():
                raise UnsupportedFeatureError(
                    self.name, "DROP VIEW RESTRICT",
                    f"{self.name} does not support DROP VIEW RESTRICT."
                )
            return True

    def format_drop_view_statement(self, expr: "DropViewStatement") -> Tuple[str, tuple]:
            """Format a DROP VIEW statement.

            Args:
                expr: The DropViewStatement to render.

            Returns:
                A ``(sql, params)`` tuple; ``params`` is always empty.

            Raises:
                TypeError: ``DropViewStatement.view`` is not a View. Another object
                kind would have had its own name rendered as the view's.
                UnsupportedFeatureError: If the dialect does not support
                    DROP VIEW, or IF EXISTS / CASCADE / RESTRICT for DROP VIEW.
            """
            if not isinstance(expr.view, View):
                raise TypeError(
                    f"DropViewStatement.view must be a View, "
                    f"got {type(expr.view).__name__}"
                )
            self.validate_drop_view_supported(expr)
            self.validate_drop_view_if_exists_supported(expr)
            self.validate_drop_view_cascade_supported(expr)
            self.validate_drop_view_restrict_supported(expr)
            if_exists_part = "IF EXISTS " if expr.if_exists else ""
            if expr.cascade:
                behavior_part = " CASCADE"
            elif expr.restrict:
                behavior_part = " RESTRICT"
            else:
                behavior_part = ""
            sql = f"DROP VIEW {if_exists_part}{expr.view.to_sql()[0]}{behavior_part}"
            return sql.strip(), ()
