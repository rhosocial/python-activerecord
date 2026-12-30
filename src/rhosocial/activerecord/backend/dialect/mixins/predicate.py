# src/rhosocial/activerecord/backend/dialect/mixins/predicate.py
"""Predicate formatting helpers for the SQL dialect layer.

Formats comparison, logical, membership, null/boolean, existence, quantified,
and pattern predicates into ``(sql, params)`` tuples.
"""

from typing import TYPE_CHECKING, Any, List, Tuple

from ...expression.functions.advanced_functions import AllPredicate, AnyPredicate, ExistsPredicate
from ...expression.bases.mixins import AliasableMixin
from .operator_predicate import OperatorPredicateMixin
from ...expression.predicates.predicates import (
    BetweenPredicate,
    ComparisonPredicate,
    DistinctFromPredicate,
    InPredicate,
    IsBooleanPredicate,
    IsNullPredicate,
    LikePredicate,
    LogicalPredicate,
)

if TYPE_CHECKING:  # pragma: no cover
    pass


#: How tightly each connective binds, in SQL's own order: ``NOT`` > ``AND`` > ``OR``.
#: A bigger number binds tighter. Used only to decide whether an operand needs
#: brackets; an operand that is not a logical connective binds tightest of all.
_CONNECTIVE_PRECEDENCE = {"OR": 1, "AND": 2, "NOT": 3}

#: What a non-connective predicate binds like -- tighter than any connective, so
#: it is never bracketed. Named rather than inlined so the comparison reads.
_BINDS_TIGHTEST = 4


def _connective_precedence(predicate: Any) -> int:
    """Return how loosely *predicate* binds, for bracket decisions.

    Args:
        predicate: An operand of a logical predicate.

    Returns:
        The operand's connective precedence, or :data:`_BINDS_TIGHTEST` for
        anything that is not a logical connective. An unknown connective is
        treated as binding tightest, which keeps the previous formatting for
        operators this layer does not model.
    """
    if isinstance(predicate, LogicalPredicate):
        return _CONNECTIVE_PRECEDENCE.get(str(predicate.op).upper(), _BINDS_TIGHTEST)
    return _BINDS_TIGHTEST


class PredicateMixin(OperatorPredicateMixin):
    """Mixin for formatting SQL predicate expressions.

    Formatting functions receive the expression instance only; every value
    they need was collected at expression construction time.

    Every formatter routes its result through :meth:`_with_alias`. A predicate
    is not confined to a WHERE clause — ``LIKE`` also appears in a SELECT list,
    inside ``CASE WHEN``, in a ``JOIN ... ON`` condition, and in DDL as a
    ``CHECK`` constraint or a partial-index predicate — and in the projection
    case the boolean needs a name like any other column. None of these
    formatters did that before, so an aliased predicate silently lost its
    alias and formatted a bare boolean.
    """

    __capability_gate__ = False

    def _with_predicate_alias(self, sql: str, expr: Any) -> str:
        """Append ``AS <alias>`` when *expr* carries one.

        Args:
            sql: The formatted predicate.
            expr: The expression node, which may carry an alias.

        Returns:
            The SQL, with the alias appended when present.
        """
        alias = expr.alias if isinstance(expr, AliasableMixin) else None
        if not alias:
            return sql
        return f"{sql} AS {self.format_identifier(alias)}"

    def format_comparison_predicate(self, expr: ComparisonPredicate) -> Tuple[str, tuple]:
        """Format a comparison predicate (``left <op> right``).

        Args:
            expr: Comparison expression exposing ``left``, ``op``, and
                ``right``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from ...expression.statements import QueryStatement

        left_sql, left_params = expr.left.to_sql()
        right_sql, right_params = expr.right.to_sql()
        if isinstance(expr.right, QueryStatement):
            right_sql = f"({right_sql})"
        # The artifact carries the operation *word*; the character is written
        # here, so a dialect that spells it differently overrides this method
        # rather than the wire format.
        symbol = expr.op.symbol
        return (
            self._with_predicate_alias(f"{left_sql} {symbol} {right_sql}", expr),
            left_params + right_params,
        )

    def format_logical_predicate(self, expr: LogicalPredicate) -> Tuple[str, tuple]:
        """Format a logical predicate (AND/OR/NOT), bracketing where it matters.

        SQL binds ``NOT`` tighter than ``AND`` and ``AND`` tighter than ``OR``,
        so a flat formatting of the operands keeps the tree's meaning only while
        the nesting follows that order. ``a AND (b OR c)`` written flat becomes
        ``a AND b OR c``, which is ``(a AND b) OR c`` -- a different predicate,
        with no error to show for it. An operand whose connective binds looser
        than its parent's is therefore bracketed; one that binds tighter (or
        equally tight) is left alone, because brackets there would be noise and
        would suggest the rule is "bracket every nesting".

        ``NOT`` already brackets its single operand, so it never needs another
        pair and never needs to add one for a child.

        Args:
            expr: Logical expression exposing ``op`` and ``operands``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        op = expr.op.upper()
        if op == "NOT" and len(expr.operands) == 1:
            sql, params = expr.operands[0].to_sql()
            return self._with_predicate_alias(f"NOT ({sql})", expr), params

        parent_precedence = _CONNECTIVE_PRECEDENCE.get(op)
        parts = []
        all_params: List[Any] = []
        for predicate in expr.operands:
            sql, params = predicate.to_sql()
            if (
                parent_precedence is not None
                and _connective_precedence(predicate) < parent_precedence
            ):
                sql = f"({sql})"
            parts.append(sql)
            all_params.extend(params)
        return self._with_predicate_alias(f" {expr.op} ".join(parts), expr), tuple(all_params)

    def format_in_predicate(self, expr: InPredicate) -> Tuple[str, tuple]:
        """Format an ``IN`` predicate.

        A ``Parameter`` wrapping a collection formats as a value list; anything
        else (e.g. a subquery) formats through its own ``to_sql()``.

        The whole ``Parameter`` is honoured rather than just its ``value``: its
        ``inline`` decision selects between inline formatting and bind
        parameters. DDL positions (``CHECK``, partial-index ``WHERE``) set that
        decision on the literals they hold, which is how ``IN`` becomes usable
        inside a CHECK constraint. Inline formatting goes through
        ``format_literal`` so escaping and quoting match every other inline
        literal.

        Args:
            expr: Membership expression exposing ``operand`` and ``values``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from ...expression.value_types.parameter import Parameter

        operand_sql, expr_params = expr.operand.to_sql()
        if isinstance(expr.values, Parameter) and isinstance(expr.values.value, (list, tuple, set)):
            values = expr.values.value
            if not values:
                return self._with_predicate_alias(f"{operand_sql} IN ()", expr), expr_params
            if expr.values.inline:
                formatted = ", ".join(self.format_literal(value) for value in values)
                return (
                    self._with_predicate_alias(f"{operand_sql} IN ({formatted})", expr),
                    expr_params,
                )
            placeholders = ", ".join([self.get_parameter_placeholder()] * len(values))
            return (
                self._with_predicate_alias(f"{operand_sql} IN ({placeholders})", expr),
                expr_params + tuple(values),
            )
        if isinstance(expr.values, (list, tuple)):
            # A structural member list: each node carries its own inline
            # decision and formats itself, so an IN list can mix binds and
            # literals without the formatter knowing either.
            formatted = [value.to_sql() for value in expr.values]
            if not formatted:
                return self._with_predicate_alias(f"{operand_sql} IN ()", expr), expr_params
            fragments = [sql for sql, _ in formatted]
            collected = expr_params + tuple(param for _, params in formatted for param in params)
            return (
                self._with_predicate_alias(f"{operand_sql} IN ({', '.join(fragments)})", expr),
                collected,
            )
        values_sql, values_params = expr.values.to_sql()
        return (
            self._with_predicate_alias(f"{operand_sql} IN {values_sql}", expr),
            expr_params + values_params,
        )

    def format_between_predicate(self, expr: BetweenPredicate) -> Tuple[str, tuple]:
        """Format a ``BETWEEN`` predicate.

        Args:
            expr: Range expression exposing ``operand``, ``low``, and ``high``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        operand_sql, expr_params = expr.operand.to_sql()
        low_sql, low_params = expr.low.to_sql()
        high_sql, high_params = expr.high.to_sql()
        return (
            self._with_predicate_alias(f"{operand_sql} BETWEEN {low_sql} AND {high_sql}", expr),
            expr_params + low_params + high_params,
        )

    def format_is_null_predicate(self, expr: IsNullPredicate) -> Tuple[str, tuple]:
        """Format an ``IS [NOT] NULL`` predicate.

        Args:
            expr: Null check expression exposing ``operand`` and ``is_not``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        operand_sql, expr_params = expr.operand.to_sql()
        not_str = " NOT" if expr.is_not else ""
        return self._with_predicate_alias(f"{operand_sql} IS{not_str} NULL", expr), expr_params

    def format_distinct_from_predicate(self, expr: DistinctFromPredicate) -> Tuple[str, tuple]:
        """Format a NULL-safe ``IS [NOT] DISTINCT FROM`` predicate.

        The default is the standard spelling, which the backends that have it
        (PostgreSQL, Firebird, Snowflake, BigQuery, SQL Server 2022+, SQLite
        3.39+) take as-is. A dialect that spells it differently overrides this
        -- Oracle answers ``NOT LNNVL(a = b)``, because ``IS NOT DISTINCT FROM``
        is ``ORA-00908`` there -- and a dialect that has no such operator at all
        is expected to **refuse** rather than substitute a different question.

        Args:
            expr: Distinctness check exposing ``left``, ``right`` and ``is_not``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        left_sql, left_params = expr.left.to_sql()
        right_sql, right_params = expr.right.to_sql()
        not_str = " NOT" if expr.is_not else ""
        return (
            self._with_predicate_alias(f"{left_sql} IS{not_str} DISTINCT FROM {right_sql}", expr),
            left_params + right_params,
        )

    def format_is_boolean_predicate(self, expr: IsBooleanPredicate) -> Tuple[str, tuple]:
        """Format an ``IS [NOT] TRUE/FALSE`` predicate.

        Args:
            expr: Boolean check expression exposing ``expr``, ``is_not``,
                and ``value``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        expr_sql, expr_params = expr.expr.to_sql()
        not_str = " NOT" if expr.is_not else ""
        bool_str = "TRUE" if expr.value else "FALSE"
        return self._with_predicate_alias(f"{expr_sql} IS{not_str} {bool_str}", expr), expr_params

    def format_exists_predicate(self, expr: ExistsPredicate) -> Tuple[str, tuple]:
        """Format an ``[NOT] EXISTS`` expression.

        Args:
            expr: Existence expression exposing ``subquery`` and ``is_not``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        subquery_sql, subquery_params = expr.subquery.to_sql()
        exists_clause = "NOT EXISTS" if expr.is_not else "EXISTS"
        return self._with_predicate_alias(f"{exists_clause} {subquery_sql}", expr), subquery_params

    def format_any_predicate(self, expr: AnyPredicate) -> Tuple[str, tuple]:
        """Format a quantified ``ANY`` comparison expression.

        Args:
            expr: Quantified expression exposing ``expr``, ``array_expr``,
                and ``op``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from ...expression.sources.subquery import Subquery
        from ...expression.value_types.parameter import Parameter

        expr_sql, expr_params = expr.expr.to_sql()
        array_expr = expr.array_expr
        # ``Parameter`` is the node that carries a Python value; a list or tuple
        # in it becomes one bind parameter rather than a formatted list.
        if isinstance(array_expr, Parameter) and isinstance(array_expr.value, (list, tuple)):
            array_sql = self.get_parameter_placeholder()
            array_params = (tuple(array_expr.value),)
        else:
            array_sql, array_params = array_expr.to_sql()
        # A subquery formats itself already parenthesised; wrapping it again
        # would turn ``ANY (SELECT ...)`` into ``ANY ((SELECT ...))``.
        operand_sql = array_sql if isinstance(array_expr, Subquery) else f"({array_sql})"
        return self._with_predicate_alias(f"({expr_sql} {expr.op} ANY {operand_sql})", expr), tuple(
            list(expr_params) + list(array_params)
        )

    def format_all_predicate(self, expr: AllPredicate) -> Tuple[str, tuple]:
        """Format a quantified ``ALL`` comparison expression.

        Args:
            expr: Quantified expression exposing ``expr``, ``array_expr``,
                and ``op``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from ...expression.sources.subquery import Subquery
        from ...expression.value_types.parameter import Parameter

        expr_sql, expr_params = expr.expr.to_sql()
        array_expr = expr.array_expr
        # ``Parameter`` is the node that carries a Python value; a list or tuple
        # in it becomes one bind parameter rather than a formatted list.
        if isinstance(array_expr, Parameter) and isinstance(array_expr.value, (list, tuple)):
            array_sql = self.get_parameter_placeholder()
            array_params = (tuple(array_expr.value),)
        else:
            array_sql, array_params = array_expr.to_sql()
        # A subquery formats itself already parenthesised; wrapping it again
        # would turn ``ALL (SELECT ...)`` into ``ALL ((SELECT ...))``.
        operand_sql = array_sql if isinstance(array_expr, Subquery) else f"({array_sql})"
        return self._with_predicate_alias(f"({expr_sql} {expr.op} ALL {operand_sql})", expr), tuple(
            list(expr_params) + list(array_params)
        )

    def format_like_predicate(self, expr: LikePredicate) -> Tuple[str, tuple]:
        """Format a ``LIKE`` predicate.

        Args:
            expr: Pattern expression exposing ``left``, ``op``, and
                ``pattern``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        left_sql, expr_params = expr.left.to_sql()
        pattern_sql, pattern_params = expr.pattern.to_sql()
        # The keyword comes from the operator, exactly as the comparison symbol
        # does: the node carries the word, the SQL spelling is written here. A
        # dialect that spells NOT LIKE differently overrides this method rather
        # than the wire format.
        return (
            self._with_predicate_alias(
                f"{left_sql} {expr.op.keyword} {pattern_sql}",
                expr,
            ),
            expr_params + pattern_params,
        )
