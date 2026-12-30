# src/rhosocial/activerecord/backend/dialect/mixins/ddl_routine.py
"""SQL routine DDL. The standard object category covers a function and a
procedure as one, so CREATE/DROP FUNCTION today and CREATE/DROP PROCEDURE
later belong to the same group."""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Function
from rhosocial.activerecord.backend.textscan import is_simple_name

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        CreateFunctionStatement,
        DropFunctionStatement,
    )


class FunctionMixin:
    __capability_kind__ = "container"

    def supports_function(self) -> bool:
        """Whether user-defined functions are supported (defaults to False)."""
        return False

    def supports_create_function(self) -> bool:
        """Whether CREATE FUNCTION is supported (defaults to False)."""
        return False

    def supports_function_or_replace(self) -> bool:
        """Whether CREATE OR REPLACE FUNCTION is supported (defaults to False)."""
        return False

    def supports_function_parameters(self) -> bool:
        """Whether function parameter lists are supported (defaults to False)."""
        return False

    def validate_create_function_supported(self, expr: "CreateFunctionStatement") -> bool:
        """One check: user-defined functions are supported. Returns True or raises."""
        if not self.supports_function():
            raise UnsupportedFeatureError(self.name, "functions")
        return True

    def validate_create_function_or_replace_supported(
        self, expr: "CreateFunctionStatement"
    ) -> bool:
        """One check: CREATE OR REPLACE FUNCTION is supported. Returns True or raises."""
        if expr.or_replace and not self.supports_function_or_replace():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE OR REPLACE FUNCTION",
                f"{self.name} does not support CREATE OR REPLACE FUNCTION.",
            )
        return True

    def validate_create_function_parameters_supported(
        self, expr: "CreateFunctionStatement"
    ) -> bool:
        """One check: CREATE FUNCTION parameter lists are supported. Returns True or raises."""
        if expr.parameters and not self.supports_function_parameters():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE FUNCTION parameters",
                f"{self.name} does not support CREATE FUNCTION parameters.",
            )
        return True

    def format_create_function_statement(
        self, expr: "CreateFunctionStatement"
    ) -> Tuple[str, tuple]:
        """Format a CREATE FUNCTION statement per SQL/PSM.

        Args:
            expr: The CreateFunctionStatement to format.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is always empty.

        Raises:
            TypeError: ``CreateFunctionStatement.function`` is not a Function.
            Another object kind would have had its own name formatted as the
            function's.
            UnsupportedFeatureError: If the dialect does not support functions.
            ValueError: If a parameter or return type contains invalid
                characters.
        """
        if not isinstance(expr.function, Function):
            raise TypeError(
                f"CreateFunctionStatement.function must be a Function, "
                f"got {type(expr.function).__name__}"
            )
        self.validate_create_function_supported(expr)

        parts = ["CREATE FUNCTION"]

        if expr.or_replace:
            self.validate_create_function_or_replace_supported(expr)
            parts.insert(1, "OR REPLACE")

        parts.append(expr.function.to_sql()[0])

        if expr.parameters:
            self.validate_create_function_parameters_supported(expr)
            param_strs = []
            for p in expr.parameters:
                name = p.get("name", "")
                param_type = p.get("type", "")
                if name and param_type:
                    # Validate parameter name and type.
                    param_name = self.format_identifier(name)
                    if not is_simple_name(param_type, extra="(),", spaces=True):
                        raise ValueError(f"Invalid parameter type '{param_type}'")
                    param_strs.append(f"{param_name} {param_type}")
                elif param_type:
                    param_strs.append(param_type)
            parts.append(f"({', '.join(param_strs)})")
        else:
            parts.append("()")

        if expr.returns:
            # Validate return type.
            if not is_simple_name(expr.returns, extra="(),", spaces=True):
                raise ValueError(f"Invalid return type '{expr.returns}'")
            parts.append(f"RETURNS {expr.returns}")

        if expr.language:
            parts.append(f"LANGUAGE {expr.language}")

        if expr.body:
            parts.append("AS")
            parts.append(f"$${expr.body}$$")

        return " ".join(parts), ()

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
                self.name,
                "DROP FUNCTION IF EXISTS",
                f"{self.name} does not support DROP FUNCTION IF EXISTS.",
            )
        return True

    def validate_drop_function_cascade_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: DROP FUNCTION CASCADE is supported. Returns True or raises."""
        if expr.cascade and not self.supports_drop_function_cascade():
            raise UnsupportedFeatureError(
                self.name,
                "DROP FUNCTION CASCADE",
                f"{self.name} does not support DROP FUNCTION CASCADE.",
            )
        return True

    def validate_drop_function_restrict_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: DROP FUNCTION RESTRICT is supported. Returns True or raises."""
        if expr.restrict and not self.supports_drop_function_restrict():
            raise UnsupportedFeatureError(
                self.name,
                "DROP FUNCTION RESTRICT",
                f"{self.name} does not support DROP FUNCTION RESTRICT.",
            )
        return True

    def format_drop_function_statement(self, expr: "DropFunctionStatement") -> Tuple[str, tuple]:
        """Format a DROP FUNCTION statement per SQL/PSM.

        Args:
            expr: The DropFunctionStatement to format.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is always empty.

        Raises:
            TypeError: ``DropFunctionStatement.function`` is not a Function.
            Another object kind would have had its own name formatted as the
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
