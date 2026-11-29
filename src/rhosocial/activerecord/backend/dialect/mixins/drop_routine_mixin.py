# src/rhosocial/activerecord/backend/dialect/mixins/drop_routine_mixin.py
"""Per-statement mixin for DropRoutineSupport. Members/order/signature mirror the protocol."""

from typing import Any, Dict, List, Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Function

class DropRoutineMixin:
    def supports_drop_function(self) -> bool:
            """Whether DROP FUNCTION is supported (defaults to False)."""
            return False

    def supports_drop_function_if_exists(self) -> bool:
            """Whether DROP FUNCTION IF EXISTS is supported (defaults to False)."""
            return False

    def supports_drop_function_cascade(self) -> bool:
            """Whether DROP FUNCTION CASCADE is supported (defaults to False)."""
            return False

    def supports_drop_function_restrict(self) -> bool:
            """Whether DROP FUNCTION RESTRICT is supported (defaults to False)."""
            return False

    def validate_drop_function_supported(self, expr: "DropFunctionStatement") -> bool:
            """One check: the dialect has functions to drop. Returns True or raises."""
            if not self.supports_function():
                raise UnsupportedFeatureError(self.name, "functions")
            return True

    def validate_drop_function_if_exists_supported(self, expr: "DropFunctionStatement") -> bool:
            """One check: DROP FUNCTION IF EXISTS is supported. Returns True or raises."""
            if expr.if_exists and not self.supports_drop_function_if_exists():
                raise UnsupportedFeatureError(
                    self.name, "DROP FUNCTION IF EXISTS",
                    f"{self.name} does not support DROP FUNCTION IF EXISTS."
                )
            return True

    def validate_drop_function_cascade_supported(self, expr: "DropFunctionStatement") -> bool:
            """One check: DROP FUNCTION CASCADE is supported. Returns True or raises."""
            if expr.cascade and not self.supports_drop_function_cascade():
                raise UnsupportedFeatureError(
                    self.name, "DROP FUNCTION CASCADE",
                    f"{self.name} does not support DROP FUNCTION CASCADE."
                )
            return True

    def validate_drop_function_restrict_supported(self, expr: "DropFunctionStatement") -> bool:
            """One check: DROP FUNCTION RESTRICT is supported. Returns True or raises."""
            if expr.restrict and not self.supports_drop_function_restrict():
                raise UnsupportedFeatureError(
                    self.name, "DROP FUNCTION RESTRICT",
                    f"{self.name} does not support DROP FUNCTION RESTRICT."
                )
            return True

    def format_drop_function_statement(self, expr: "DropFunctionStatement") -> Tuple[str, tuple]:
            """Format a DROP FUNCTION statement per SQL/PSM.

            Args:
                expr: The DropFunctionStatement to render.

            Returns:
                A ``(sql, params)`` tuple; ``params`` is always empty.

            Raises:
                TypeError: ``DropFunctionStatement.function`` is not a Function.
                Another object kind would have had its own name rendered as the
                function's.
                UnsupportedFeatureError: If the dialect does not support functions.
            """
            if not isinstance(expr.function, Function):
                raise TypeError(
                    f"DropFunctionStatement.function must be a Function, "
                    f"got {type(expr.function).__name__}"
                )
            self.validate_drop_function_supported(expr)
            self.validate_drop_function_if_exists_supported(expr)
            self.validate_drop_function_cascade_supported(expr)
            self.validate_drop_function_restrict_supported(expr)

            parts = ["DROP FUNCTION"]

            if expr.if_exists:
                parts.append("IF EXISTS")

            parts.append(expr.function.to_sql()[0])

            if expr.parameters:
                param_types = ", ".join(expr.parameters)
                parts.append(f"({param_types})")

            if expr.cascade:
                parts.append("CASCADE")
            elif expr.restrict:
                parts.append("RESTRICT")

            return " ".join(parts), ()
