# src/rhosocial/activerecord/backend/dialect/mixins/join.py
"""Dialect mixins for JOIN clauses.

Declares support for the various JOIN families and formats JOIN, LATERAL
JOIN, and table-function source expressions into dialect SQL.
"""

from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.expression.query_parts import JoinType
from rhosocial.activerecord.backend.expression.sources import LateralExpression

from ..exceptions import UnsupportedFeatureError
from ...textscan import split_top_level

if TYPE_CHECKING:  # pragma: no cover
    from ...expression import bases
    from ...expression.query_parts.query_parts import JoinClause


def _is_ascii_name_char(char: str) -> bool:
    """Whether *char* is part of an ASCII identifier word."""
    return (
        "A" <= char <= "Z" or "a" <= char <= "z" or "0" <= char <= "9" or char == "_"
    )


def _is_declared_column_type(text: str) -> bool:
    """Whether *text* is a column type spelling a set-returning function may declare.

    The grammar is a leading word run that may contain spaces (``double
    precision``), an optional precision of one or two numbers (``numeric(10,
    2)``), then any number of ``[]`` array markers.
    """
    length = len(text)
    if not length or not (_is_ascii_name_char(text[0]) and not text[0].isdigit()):
        return False
    index = 1
    while index < length and (_is_ascii_name_char(text[index]) or text[index] == " "):
        index += 1
    if index < length and text[index] == "(":
        close = text.find(")", index + 1)
        if close == -1:
            return False
        pieces = split_top_level(text[index + 1 : close], ",")
        if len(pieces) > 2:
            return False
        for piece in pieces:
            stripped = piece.strip()
            if not stripped or not all(char.isdecimal() for char in stripped):
                return False
        index = close + 1
    while index < length and text[index] == "[":
        index += 1
        if index >= length or text[index] != "]":
            return False
        index += 1
    return index == length


class LateralJoinMixin:
    """Mixin for LATERAL join support.

    Dialects without native LATERAL support may override
    :meth:`format_lateral_expression` to translate it into an equivalent
    syntax (for example CROSS APPLY).
    """

    def supports_lateral_join(self) -> bool:
        """Whether LATERAL joins are supported. Defaults to False."""
        return False

    def format_lateral_expression(self, expr: "LateralExpression") -> "Tuple[str, tuple]":
        """Format a :class:`~...expression.sources.query_sources.LateralExpression` node.

        The node is a plain row source, so this formatter emits only the
        ``LATERAL`` marker, the wrapped expression and the alias spelled by
        this dialect. The join around it is the :class:`JoinClause`'s
        responsibility.

        Args:
            expr: The LateralExpression node containing the wrapped expression
                and optional alias.

        Returns:
            Tuple of (SQL string, parameters tuple) for the expression.

        Raises:
            UnsupportedFeatureError: If the dialect does not support LATERAL
                joins. Backends only override this method to translate LATERAL
                into an alternative syntax (e.g. CROSS APPLY).
        """
        if not self.supports_lateral_join():
            raise UnsupportedFeatureError(
                self.name,
                "LATERAL join",
                "Restructure the query with a plain subquery or a CTE instead.",
            )
        expr_sql, expr_params = expr.expression.to_sql()
        return self.append_source_alias(f"LATERAL {expr_sql}", expr), expr_params

    def validate_table_function_columns_aligned(self, expr: "bases.BaseExpression") -> bool:
        """One check: declared column types align with column names.

        Returns True or raises.
        """
        from ...expression.sources.query_sources import TableFunctionExpression

        if isinstance(expr, TableFunctionExpression):
            column_types = expr.column_types
            column_names = expr.column_names
            if column_types and column_names and len(column_types) != len(column_names):
                raise ValueError("column_types and column_names must have the same length")
        return True

    def format_table_function_expression(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format a :class:`~...expression.sources.query_sources.TableFunctionExpression` node.

        Args:
            expr: The TableFunctionExpression node containing the function
                name, arguments, optional alias, and optional column names.

        Returns:
            Tuple of (SQL string, parameters tuple) for the expression.
        """
        args_sql = []
        all_params: list = []
        for arg in expr.args:
            arg_sql, arg_params = arg.to_sql()
            args_sql.append(arg_sql)
            all_params.extend(arg_params)
        func_name = expr.func_name
        alias = expr.alias
        column_names = expr.column_names
        args_str = ", ".join(args_sql)

        cols_sql = ""
        if column_names:
            from ...expression.sources.query_sources import TableFunctionExpression

            column_types = (
                expr.column_types if isinstance(expr, TableFunctionExpression) else []
            )
            if column_types:
                self.validate_table_function_columns_aligned(expr)
                pairs = ", ".join(
                    f"{self.format_identifier(name)} {self._format_column_type(kind)}"
                    for name, kind in zip(column_names, column_types)
                )
            else:
                pairs = ", ".join(
                    self.format_identifier(name) for name in column_names
                )
            cols_sql = f"({pairs})"

        if alias is not None:
            sql = f"{func_name.upper()}({args_str}) AS {self.format_identifier(alias)}{cols_sql}"
        else:
            sql = f"{func_name.upper()}({args_str}){cols_sql}"
        return sql, tuple(all_params)

    def _format_column_type(self, type_name: str) -> str:
        """Format a declared column type from a set-returning function.

        Type names are DDL vocabulary (``int``, ``double precision``,
        ``numeric(10, 2)``), not identifiers, so they cannot go through
        ``format_identifier``. A conservative character check keeps a
        caller-supplied type from becoming an extra SQL statement.
        """
        if not isinstance(type_name, str) or not _is_declared_column_type(type_name.strip()):
            raise ValueError(f"Unsupported column type spelling: {type_name!r}")
        return type_name.strip()


class JoinMixin:
    """Mixin for JOIN clause support.

    Dialects advertise which JOIN families they implement through the
    ``supports_*_join`` probes, and :meth:`format_join_clause` formats the
    clause while validating that support.
    """
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_explicit_inner_join(self) -> bool:
        return False  # default: not supported

    def supports_straight_join(self) -> bool:
        """Whether MySQL STRAIGHT_JOIN is supported. Defaults to False."""
        return False

    def supports_inner_join(self) -> bool:
        """Whether INNER JOIN is supported. Defaults to True."""
        return True

    def supports_left_join(self) -> bool:
        """Whether LEFT JOIN is supported. Defaults to True."""
        return True

    def supports_right_join(self) -> bool:
        """Whether RIGHT JOIN is supported. Defaults to False."""
        return False

    def supports_full_join(self) -> bool:
        """Whether FULL JOIN is supported. Defaults to False."""
        return False

    def supports_cross_join(self) -> bool:
        """Whether CROSS JOIN is supported. Defaults to True."""
        return True

    def supports_natural_join(self) -> bool:
        """Whether NATURAL JOIN is supported. Defaults to True."""
        return True

    def validate_join_has_condition(self, expr: "JoinClause") -> bool:
        """One check: a non-CROSS join carries ON or USING.

        Returns True or raises.
        """
        if not expr.natural and expr.join_type is not JoinType.CROSS:
            if not expr.condition and not expr.using:
                raise ValueError(f"{expr.join_type.phrase} requires a condition or USING clause.")
        return True

    def format_join_clause(self, expr: "JoinClause") -> "Tuple[str, tuple]":
        """Format a JOIN expression into dialect SQL.

        Validates support for the given join type using the ``supports_*``
        protocol methods before formatting the clause.

        Args:
            expr: The JoinClause node to format.

        Returns:
            Tuple of (SQL string, parameters tuple) for the join clause.

        Raises:
            UnsupportedFeatureError: If the join type or NATURAL modifier is
                not supported by this dialect.
            ValueError: If a non-CROSS join has neither a condition nor a
                USING clause.
        """
        from ...expression import JoinClause, QueryStatement

        # The node carries the join *word*; the SQL phrase is the enum's, so the
        # artifact never spells a join. The capability is read off the member,
        # not off parsed text: LEFT_OUTER needs exactly what LEFT needs, and
        # splitting "LEFT OUTER JOIN" on a space to rediscover that was how the
        # two could drift apart. STRAIGHT is a common operation with a MySQL
        # spelling, so a dialect that does not answer for it refuses here rather
        # than emitting SQL the server will reject.
        join_type = expr.join_type

        if join_type in (JoinType.INNER, JoinType.JOIN) and not self.supports_inner_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)
        elif join_type in (JoinType.LEFT, JoinType.LEFT_OUTER) and not self.supports_left_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)
        elif join_type in (JoinType.RIGHT, JoinType.RIGHT_OUTER) and not self.supports_right_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)
        elif join_type in (JoinType.FULL, JoinType.FULL_OUTER) and not self.supports_full_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)
        elif join_type is JoinType.CROSS and not self.supports_cross_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)
        elif join_type is JoinType.STRAIGHT and not self.supports_straight_join():
            raise UnsupportedFeatureError(self.name, join_type.phrase)

        if expr.natural and not self.supports_natural_join():
            raise UnsupportedFeatureError(self.name, "NATURAL JOIN")

        all_params = []

        # Format left and right sides of the join
        left_sql, left_params = expr.left_table.to_sql()
        if isinstance(expr.left_table, (QueryStatement, JoinClause)):
            left_sql = f"({left_sql})"
        all_params.extend(left_params)

        right_sql, right_params = expr.right_table.to_sql()
        if isinstance(expr.right_table, (QueryStatement, JoinClause)):
            right_sql = f"({right_sql})"
        all_params.extend(right_params)

        # Create the join clause
        join_parts = [left_sql]

        if expr.natural:
            join_parts.append("NATURAL")

        join_parts.append(join_type.phrase)
        join_parts.append(right_sql)

        self.validate_join_has_condition(expr)

        # Handle ON or USING clause, which are not used with NATURAL JOIN
        if not expr.natural:
            if expr.condition:
                cond_sql, cond_params = expr.condition.to_sql()
                join_parts.append(f"ON {cond_sql}")
                all_params.extend(cond_params)
            elif expr.using:
                using_cols = ", ".join(self.format_identifier(col) for col in expr.using)
                join_parts.append(f"USING ({using_cols})")

        sql = " ".join(join_parts)

        # Add alias for the joined result if provided
        if expr.alias:
            sql = f"({sql}) AS {self.format_identifier(expr.alias)}"
        return sql, tuple(all_params)
