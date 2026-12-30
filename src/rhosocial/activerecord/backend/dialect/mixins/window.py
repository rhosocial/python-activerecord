# src/rhosocial/activerecord/backend/dialect/mixins/window.py
"""Window function and WINDOW clause formatting for the dialect layer.

Provides capability probes and SQL formatting for window specifications,
frames, and named window definitions. Function *calls* with an ``OVER``
clause are formatted by :meth:`FunctionCallMixin.format_function_call`, which
composes this module's specification formatters; there is no separate
window-call formatter.
"""
from typing import Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError
from ...expression import bases

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.advanced_functions import (
        WindowSpecification,
        WindowFrameSpecification,
        WindowClause,
        WindowDefinition,
    )


class WindowFunctionMixin:
    """Mixin providing window function and WINDOW clause support."""
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_window_functions(self) -> bool:
        """Whether window functions are supported.

        Defaults to False; dialects that support them override this.
        """
        return False

    def supports_window_frame_clause(self) -> bool:
        """Whether window frame clauses (ROWS/RANGE) are supported.

        Defaults to False; dialects that support them override this.
        """
        return False

    def format_window_function_call(self, expr: "bases.BaseExpression") -> Tuple[str, tuple]:
        raise UnsupportedFeatureError(self.name, "format_window_function_call")

    def validate_window_spec_has_components(self, expr: "WindowSpecification") -> bool:
        """One check: a window spec carries PARTITION BY, ORDER BY or FRAME.

        Returns True or raises.
        """
        has_partition = bool(expr.partition_by)
        has_order = bool(expr.order_by and expr.order_by.expressions)
        has_frame = bool(expr.frame)
        if not (has_partition or has_order or has_frame):
            raise ValueError(
                "Window specification must have at least one component: "
                "PARTITION BY, ORDER BY, or FRAME."
            )
        return True

    def format_window_specification(self, expr: "WindowSpecification") -> Tuple[str, tuple]:
        """Format a window specification (PARTITION BY / ORDER BY / frame).

        Args:
            expr: WindowSpecification exposing ``partition_by``,
                ``order_by``, and ``frame``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If window functions are unsupported.
            ValueError: If the specification has no components.
        """
        if not self.supports_window_functions():
            raise UnsupportedFeatureError(self.name, "window functions")

        self.validate_window_spec_has_components(expr)

        all_params = []

        parts = []

        # PARTITION BY
        if expr.partition_by:
            partition_parts = []
            for part in expr.partition_by:
                if isinstance(part, bases.BaseExpression):
                    part_sql, part_params = part.to_sql()
                    partition_parts.append(part_sql)
                    all_params.extend(part_params)
                else:
                    partition_parts.append(self.format_identifier(str(part)))
            parts.append("PARTITION BY " + ", ".join(partition_parts))

        # ORDER BY
        if expr.order_by and expr.order_by.expressions:
            # expr.order_by is now a single OrderByClause, so call its to_sql method
            # The OrderByClause.to_sql() method already includes "ORDER BY" keyword
            clause_sql, clause_params = expr.order_by.to_sql()
            parts.append(clause_sql)
            all_params.extend(clause_params)

        # Frame
        if expr.frame:
            # We need to implement format_window_frame_specification in the mixin
            frame_sql, frame_params = self.format_window_frame_specification(expr.frame)
            parts.append(frame_sql)
            all_params.extend(frame_params)

        return " ".join(parts), tuple(all_params)

    def format_window_frame_specification(self, expr: "WindowFrameSpecification") -> Tuple[str, tuple]:
        """Format a window frame specification.

        Args:
            expr: WindowFrameSpecification exposing ``frame_type``,
                ``start_frame``, and ``end_frame``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If frame clauses are unsupported.
        """
        if not self.supports_window_frame_clause():
            raise UnsupportedFeatureError(self.name, "window frame specification")

        parts = [expr.frame_type]
        if expr.end_frame:
            parts.append(f"BETWEEN {expr.start_frame} AND {expr.end_frame}")
        else:
            parts.append(expr.start_frame)
        return " ".join(parts), ()

    def validate_window_clause_has_definitions(self, expr: "WindowClause") -> bool:
        """One check: a WINDOW clause carries at least one definition.

        Returns True or raises.
        """
        if not expr.definitions:
            raise ValueError("WindowClause must contain at least one window definition.")
        return True

    def format_window_clause(self, expr: "WindowClause") -> Tuple[str, tuple]:
        """Format a complete WINDOW expr.

        Args:
            expr: WindowClause exposing ``definitions``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If window functions are unsupported.
            ValueError: If the expr has no window definitions.
        """
        if not self.supports_window_functions():
            raise UnsupportedFeatureError(self.name, "WINDOW expr")

        self.validate_window_clause_has_definitions(expr)

        all_params = []
        def_parts = []

        for defn in expr.definitions:
            def_sql, def_params = self.format_window_definition(defn)
            def_parts.append(def_sql)
            all_params.extend(def_params)

        return f"WINDOW {', '.join(def_parts)}", tuple(all_params)

    def format_window_definition(self, expr: "WindowDefinition") -> Tuple[str, tuple]:
        """Format a named window definition.

        Args:
            expr: WindowDefinition exposing ``name`` and ``specification``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If window functions are unsupported.
        """
        if not self.supports_window_functions():
            raise UnsupportedFeatureError(self.name, "window definition")

        spec_sql, spec_params = self.format_window_specification(expr.specification)
        window_def = f"{self.format_identifier(expr.name)} AS ({spec_sql})"
        return window_def, spec_params
