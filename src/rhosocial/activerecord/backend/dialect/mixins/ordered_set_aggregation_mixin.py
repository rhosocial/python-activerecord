# .../mixins/ordered_set_aggregation_mixin.py
"""Per-feature mixin for OrderedSetAggregationSupport. Members/order/signature mirror the protocol."""

from typing import TYPE_CHECKING, Tuple

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.advanced_functions import OrderedSetAggregation


class OrderedSetAggregationMixin:
    __capability_group__ = "ordered_set_aggregation"
    __capability_gate__ = True

    def supports_ordered_set_aggregation(self) -> bool:
        """Whether ordered-set aggregate functions are supported.

        Defaults to False; dialects that render ``WITHIN GROUP`` override this
        to return True.
        """
        return False

    def validate_ordered_set_aggregation_gate(
        self, expr: "OrderedSetAggregation"
    ) -> bool:
        """One check: ordered-set aggregates are supported. Returns True or raises."""
        if not self.supports_ordered_set_aggregation():
            raise UnsupportedFeatureError(self.name, "ordered-set aggregate functions")
        return True

    def format_ordered_set_aggregation(self, expr: "OrderedSetAggregation") -> "Tuple[str, tuple]":
        """Format an ordered-set aggregate function call.

        Args:
            expr: "OrderedSetAggregation" object to format.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expression.

        Raises:
            UnsupportedFeatureError: If the dialect does not support ordered-set
                aggregate functions.
        """
        self.validate_ordered_set_aggregation_gate(expr)

        # Format function arguments
        func_args_sql, func_args_params = [], []
        for arg in expr.args:
            arg_sql, arg_params = arg.to_sql()
            func_args_sql.append(arg_sql)
            func_args_params.extend(arg_params)

        # Get the ORDER BY SQL from the OrderByClause object
        order_by_sql, order_by_params = expr.order_by.to_sql()
        sql = f"{expr.func_name.upper()}({', '.join(func_args_sql)}) WITHIN GROUP ({order_by_sql})"

        all_params = func_args_params + list(order_by_params)

        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"

        return sql, tuple(all_params)
