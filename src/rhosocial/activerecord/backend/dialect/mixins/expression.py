# .../mixins/expression.py
"""Base expression formatting mixin. Sub-features live in their own mixins."""

from typing import Any, List, Optional, Tuple
from ...expression import bases
from ...expression.functions.cast_expression import CastExpression
from ...expression.objects.qualified_identifier import QualifiedIdentifier
from ...expression.sources.subquery import Subquery
from ...expression.value_types.literals import Identifier
from ...expression.bases.mixins import AliasableMixin
from ...expression.operators.operators import (
    ArithmeticOperation,
    BinaryExpression,
    RawSQL,
    RawSQLPredicate,
    SQLOperation,
    ConcatenationOperation,
    UnaryExpression,
)
from ...expression.operators.parenthesized import ParenthesizedExpression
from .function_call import FunctionCallMixin
from .named_argument import NamedArgumentMixin
from .filter_clause_mixin import FilterClauseMixin
from .ordered_set_aggregation_mixin import OrderedSetAggregationMixin
from .wildcard_mixin import WildcardMixin


def _concatenation_operands(expr: ConcatenationOperation):
    """Flatten a binary concatenation chain into its operands in order."""
    if isinstance(expr.left, ConcatenationOperation):
        yield from _concatenation_operands(expr.left)
    else:
        yield expr.left
    if isinstance(expr.right, ConcatenationOperation):
        yield from _concatenation_operands(expr.right)
    else:
        yield expr.right


class ExpressionMixin(
    FunctionCallMixin,
    FilterClauseMixin,
    OrderedSetAggregationMixin,
    WildcardMixin,
    NamedArgumentMixin,
):
    __capability_gate__ = False

    def format_identifier_expression(self, expr: Identifier) -> Tuple[str, tuple]:
            """Format an :class:`~...expression.value_types.literals.Identifier` node.

            Args:
                expr: Identifier expression exposing ``name`` and
                    ``name_need_quote``.

            Returns:
                A ``(sql, params)`` tuple; ``params`` is empty.
            """
            return self.format_identifier(expr.name, expr.name_need_quote), ()

    def format_qualified_identifier(self, expr: QualifiedIdentifier) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.objects.qualified_identifier.QualifiedIdentifier`.

            Args:
                expr: Qualified identifier optionally carrying a schema.

            Returns:
                A ``(sql, params)`` tuple; ``params`` is empty.
            """
            if expr.schema:
                return (
                    f"{self.format_identifier(expr.schema, expr.schema_need_quote)}."
                    f"{self.format_identifier(expr.name, expr.name_need_quote)}",
                    (),
                )
            return self.format_identifier(expr.name, expr.name_need_quote), ()

    def format_parameter_expression(self, expr: "bases.Parameter") -> Tuple[str, tuple]:
            """Format a value held at one position of an expression.

            Args:
                expr: The parameter carrying ``value`` and ``inline``.

            Returns:
                A ``(sql, params)`` tuple; ``params`` holds the value when it is
                formatted as a bind parameter, otherwise it is empty.

            ``expr.inline`` is the only decision here. ``False`` — the default, and
            what every DQL/DML data position wants — emits a placeholder and hands
            the value to the driver. ``True`` writes the value as SQL text through
            the dialect's controlled literal construction (escaped, quoted), for
            the DDL syntax positions that accept no bind parameters. Because the
            answer lives on the parameter, a node holding several values can treat
            them differently without the formatter learning anything new.

            There is no alias to apply. A parameter is the one thing in the tree with
            nothing to name: a bind parameter belongs to the driver, and inline SQL
            text is text.
            """
            if expr.inline:
                return self.format_literal(expr.value), ()
            return self.get_parameter_placeholder(), (expr.value,)

    def format_parenthesized_expression(self, expr: ParenthesizedExpression) -> Tuple[str, tuple]:
        """Format a parenthesized expression: ``(child)`` with the child's params."""
        sql, params = expr.expression.to_sql()
        return f"({sql})", params

    def format_cast_expression(self, expr: CastExpression) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.functions.cast_expression.CastExpression` node.

            Args:
                expr: Cast expression exposing ``expression``, ``target_type`` and
                    optional ``alias``.

            Returns:
                A ``(sql, params)`` tuple carrying the wrapped expression's
                parameters.

            ``CAST(expr AS type)`` is a unary tree node; the wrapped expression
            formats through its own ``to_sql()`` and the target through
            its own ``to_sql()``. The type position is a grammar production and
            cannot be bound, so it is validated before either child formats: a
            node that merely collected a raw string is refused here rather than
            having that string spelled into the statement.
            """
            expr.validate_target_type()
            expr_sql, params = expr.expression.to_sql()
            # The target is an expression, so it formats itself and this
            # concatenates. Interpolating it would have produced
            # `col::IntegerType()` instead of `col::INTEGER`.
            type_sql, _ = expr.target_type.to_sql()
            sql = f"CAST({expr_sql} AS {type_sql})"
            if expr.alias:
                sql = f"{sql} AS {self.format_identifier(expr.alias)}"
            return sql, params

    def format_sql_operation(self, expr: SQLOperation) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.SQLOperation` (n-ary).

            Args:
                expr: SQL operation exposing ``op`` and ``operands``.

            Returns:
                A ``(sql, params)`` tuple of ``op(arg, ...)``; ``params`` is the
                concatenation of the operands' parameters.
            """
            formatted_operands_sql = []
            params: List[Any] = []
            for operand in expr.operands:
                operand_sql, operand_params = operand.to_sql()
                formatted_operands_sql.append(operand_sql)
                params.extend(operand_params)
            if expr.operands:
                return f"{expr.op}({', '.join(formatted_operands_sql)})", tuple(params)
            return f"{expr.op}()", tuple(params)

    def format_binary_expression(self, expr: BinaryExpression) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.BinaryExpression`.

            Args:
                expr: Binary expression exposing ``left``, ``op`` and ``right``.

            Returns:
                A ``(sql, params)`` tuple of ``left op right``.
            """
            left_sql, left_params = expr.left.to_sql()
            right_sql, right_params = expr.right.to_sql()
            sql = f"{left_sql} {expr.op} {right_sql}"
            alias = expr.alias if isinstance(expr, AliasableMixin) else None
            if alias:
                sql = f"{sql} AS {self.format_identifier(alias)}"
            return sql, left_params + right_params

    def format_concatenation_operation(
            self, expr: "ConcatenationOperation"
        ) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.ConcatenationOperation`.

            The node states the *intent* — its kind is ``concatenation_operation``
            and it carries no operator parameter; this formatter states the
            spelling this dialect writes for that intent.

            Args:
                expr: The concatenation node exposing ``left`` and ``right``.

            Returns:
                A ``(sql, params)`` tuple.
            """
            operands = list(_concatenation_operands(expr))
            formatted = [operand.to_sql() for operand in operands]
            sql_parts = [part[0] for part in formatted]
            params = tuple(parameter for part in formatted for parameter in part[1])
            from ...suggestion.definitions.string_concatenation import (
                ConcatenationMechanism,
                StringConcatenationRequest,
            )

            answer = self.suggest_string_concatenation(
                StringConcatenationRequest(operand_count=len(operands))
            )
            if answer.mechanism is ConcatenationMechanism.FUNCTION:
                function = answer.function
                sql = f"{function}({', '.join(sql_parts)})"
            else:
                # An absent answer means the dialect's default is the
                # operator: the request was lenient and the function form was
                # not available for this operand count.
                sql = " || ".join(sql_parts)
            alias = expr.alias if isinstance(expr, AliasableMixin) else None
            if alias:
                sql = f"{sql} AS {self.format_identifier(alias)}"
            return sql, params

    def format_unary_expression(self, expr: UnaryExpression) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.UnaryExpression`.

            Args:
                expr: Unary expression exposing ``operand``, ``op`` and ``pos``.

            Returns:
                A ``(sql, params)`` tuple with the operator placed before or after
                the operand according to ``pos``.
            """
            operand_sql, operand_params = expr.operand.to_sql()
            if expr.pos == "before":
                return f"{expr.op} {operand_sql}", operand_params
            return f"{operand_sql} {expr.op}", operand_params

    def format_arithmetic_operation(self, expr: ArithmeticOperation) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.ArithmeticOperation`.

            Args:
                expr: Arithmetic operation exposing ``left``, ``op`` and ``right``.

            Returns:
                A ``(sql, params)`` tuple; parentheses are inserted where dictated
                by the operator-precedence table.

            The node's ``op`` is an operation word (``add``/``sub``/``mul``/
            ``div``/``mod``), and the formatted SQL takes the character the word
            maps to in the class's ``OPERATOR_SYMBOLS`` table. Parenthesization
            follows ``OPERATOR_PRECEDENCE``, keyed by the same words.
            """
            left_sql, left_params = expr.left.to_sql()
            right_sql, right_params = expr.right.to_sql()

            current_precedence = expr.OPERATOR_PRECEDENCE.get(expr.op, 0)
            if self._needs_parens(expr.left, current_precedence):
                left_sql = f"({left_sql})"
            if self._needs_parens(expr.right, current_precedence):
                right_sql = f"({right_sql})"

            sql = f"{left_sql} {expr.OPERATOR_SYMBOLS[expr.op]} {right_sql}"
            params = left_params + right_params
            if expr.alias:
                sql = f"{sql} AS {self.format_identifier(expr.alias)}"
            return sql, params

    def format_raw_sql(self, expr: RawSQL) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.RawSQL`.

            Args:
                expr: Raw SQL expression exposing ``expression`` and ``params``.

            Returns:
                A ``(sql, params)`` tuple of the raw SQL text and its parameters.

            The raw SQL text is embedded verbatim together with its parameters —
            it bypasses the constructing mechanism by design and is the caller's
            responsibility to keep safe.

            ``params`` holds :class:`~...expression.value_types.parameter.Parameter` nodes rather than
            bare values, which is what lets each bind value keep its kind on the wire
            (§10). A driver binds plain values, so the nodes are unwrapped here — the
            one boundary that owes the driver something it can actually use.
            """
            return expr.expression, tuple(p.value for p in expr.params)

    def format_raw_sql_predicate(self, expr: "RawSQLPredicate") -> Tuple[str, tuple]:
            """Format a :class:`~...expression.operators.operators.RawSQLPredicate`.

            Args:
                expr: Raw SQL predicate exposing ``expression`` and ``params``.

            Returns:
                A ``(sql, params)`` tuple of the raw SQL text and its parameters.

            A predicate and a value are two nodes with two formatters, even though
            both embed their text verbatim: the binding is one node to one
            formatter, and a shared name would mean an override of one changed the
            formatting of the other. The formatting itself is the same, so this
            delegates rather than repeating it.
            """
            return self.format_raw_sql(expr)

    def format_subquery(self, expr: Subquery) -> Tuple[str, tuple]:
            """Format a :class:`~...expression.sources.subquery.Subquery` (parenthesized query).

            Args:
                expr: Subquery exposing ``query_input``, ``query_params`` and
                    optional ``alias``.

            Returns:
                A ``(sql, params)`` tuple wrapping the query in parentheses.
            """
            sql = f"({expr.query_input})"
            if expr.alias:
                sql = f"{sql} AS {self.format_identifier(expr.alias)}"
            return sql, expr.query_params

    def format_values_expression(self, expr: "bases.BaseExpression") -> Tuple[str, tuple]:
            """Format a :class:`~...expression.sources.query_sources.ValuesExpression` node.

            Each cell is either an expression, which is formatted in place, or a
            plain value, which becomes a bind parameter -- the same rule
            :meth:`~.relation_source.format_values_table` applies to a row
            constructor, and for the same reason. Writing a placeholder for every
            cell and handing the cells themselves to the driver looks equivalent
            for a table of literals and is wrong the moment a cell is not one: a
            ``Column`` in a row formatted as ``?`` and reached the driver as a node.

            Args:
                expr: VALUES expression exposing ``values``, optional ``alias`` and
                    optional ``column_names``.

            Returns:
                A ``(sql, params)`` tuple.
            """
            values = expr.values
            alias = expr.alias
            column_names = expr.column_names
            placeholder = self.get_parameter_placeholder()
            all_params: List[Any] = []
            rows_sql = []
            for row in values:
                cells_sql = []
                for cell in row:
                    if isinstance(cell, bases.BaseExpression):
                        cell_sql, cell_params = cell.to_sql()
                        all_params.extend(cell_params)
                        cells_sql.append(cell_sql)
                    else:
                        all_params.append(cell)
                        cells_sql.append(placeholder)
                rows_sql.append(f"({', '.join(cells_sql)})")
            values_sql = ", ".join(rows_sql)
            cols_sql = ""
            if column_names:
                cols_sql = f"({', '.join(self.format_identifier(name) for name in column_names)})"
            if alias is not None:
                sql = f"(VALUES {values_sql}) AS {self.format_identifier(alias)}{cols_sql}"
            else:
                sql = f"VALUES {values_sql}{cols_sql}"
            return sql, tuple(all_params)

    def validate_case_has_branches(self, expr: "bases.BaseExpression") -> bool:
            """One check: a CASE carries at least one WHEN/THEN pair.

            Returns True or raises.
            """
            if not expr.cases:
                raise ValueError("CASE expression must have at least one WHEN/THEN condition-result pair.")
            return True

    def format_case_expression(self, expr: "bases.BaseExpression") -> Tuple[str, tuple]:
            """Format a :class:`~...expression.functions.advanced_functions.CaseExpression` node.

            Args:
                expr: CASE expression exposing optional ``value``, ``cases`` (a
                    list of condition/result pairs), optional ``else_result`` and
                    optional ``alias``.

            Returns:
                A ``(sql, params)`` tuple of the formatted CASE expression.

            Raises:
                ValueError: If the CASE expression has no WHEN/THEN pairs.
            """
            value_sql = value_params = None
            if expr.value is not None:
                value_sql, value_params = expr.value.to_sql()
            all_params = list(value_params) if value_params else []
            self.validate_case_has_branches(expr)
            parts = ["CASE"]
            if value_sql:
                parts.append(value_sql)
            for condition, result in expr.cases:
                condition_sql, condition_params = condition.to_sql()
                result_sql, result_params = result.to_sql()
                parts.append(f"WHEN {condition_sql} THEN {result_sql}")
                all_params.extend(condition_params)
                all_params.extend(result_params)
            if expr.else_result is not None:
                else_result_sql, else_result_params = expr.else_result.to_sql()
                parts.append(f"ELSE {else_result_sql}")
                all_params.extend(else_result_params)
            parts.append("END")
            case_sql = " ".join(parts)
            if expr.alias:
                case_sql = f"{case_sql} AS {self.format_identifier(expr.alias)}"
            return case_sql, tuple(all_params)


    def _needs_parens(self, operand, current_precedence):
        """Check if an arithmetic operand needs parentheses based on precedence."""
        from ...expression.operators.operators import ArithmeticOperation

        if isinstance(operand, ArithmeticOperation):
            return operand.OPERATOR_PRECEDENCE.get(operand.op, 0) < current_precedence
        return False
    STRING_CONCATENATION: Optional[str] = None
