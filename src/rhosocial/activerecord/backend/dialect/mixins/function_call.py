# src/rhosocial/activerecord/backend/dialect/mixins/function_call.py
"""Function-call expression formatting.

Scalar and aggregate calls are a value-expression concern, not a schema object:
the standard has no function-call object category, so this is not part of the
SQL routine DDL domain. Separated from ddl_routine so the two do not share a
group name.
"""

from typing import Any, List, Tuple

from rhosocial.activerecord.backend.expression import bases


class FunctionCallMixin:
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def format_function_call(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format a function call expression, scalar or aggregate.

        Formats ``NAME(args)`` with optional ``DISTINCT``, a trailing
        ``FILTER (WHERE ...)`` clause and a trailing ``OVER (...)`` window
        clause, in that order, followed by ``AS alias``. ``COUNT(*)`` is
        special-cased so that a wildcard argument formats as ``*``. Niladic
        functions with no arguments and no ``DISTINCT`` omit the parentheses.
        Every argument must be an expression: a bare value fails to format
        rather than being turned into a bind parameter here, because the
        formatter does not decide what a caller meant. A value goes through
        :class:`~...expression.value_types.parameter.Parameter` at the call site.

        The first thing it does is refuse a call this dialect's version
        predates (:meth:`~.base.SQLDialectBase.check_function_version`), so a
        backend that records a floor for the name gets the refusal instead of
        SQL the server will reject.

        Args:
            expr: The function call expression to format.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: If a ``FILTER`` clause is requested on a
                dialect that does not support it, an ``OVER`` clause is
                requested on a dialect that does not support window
                functions, or the dialect records a version floor for this
                function that its version is below.
        """
        from ...expression.value_types.wildcards import RowCountWildcard
        from ..protocols import FilterClauseSupport, WindowFunctionSupport

        self.check_function_version(expr.func_name)

        if (
            expr.func_name.upper() == "COUNT"
            and len(expr.args) == 1
            and isinstance(expr.args[0], RowCountWildcard)
        ):
            args_sql = ["*"]
            args_params = []
        else:
            args_sql = []
            args_params = []
            for arg in expr.args:
                # A factory that accepts a bare value is deciding what it
                # meant; the formatter refuses instead of manufacturing the
                # Parameter the caller should have written (see the docstring).
                sql_part, params_part = arg.to_sql()
                args_sql.append(sql_part)
                args_params.append(params_part)

        distinct = "DISTINCT " if expr.is_distinct else ""
        args_sql_str = ", ".join(args_sql)

        name = expr.func_name.upper()
        schema = expr.schema_name
        if schema:
            # A schema-qualified name is quoted, so its case becomes literal.
            # Function names are created unquoted (Postgres folds them to
            # lower case), so the quoted spelling must be the folded one --
            # ``"cms"."SEARCH_LANG"(...)`` would address a function that does
            # not exist, however the caller spelled the name.
            escaped_schema = schema.replace('"', '""')
            escaped_name = expr.func_name.lower().replace('"', '""')
            name = f'"{escaped_schema}"."{escaped_name}"'

        if expr.niladic and not args_sql and not distinct:
            func_call_sql = name
        else:
            func_call_sql = f"{name}({distinct}{args_sql_str})"

        all_params: List[Any] = []
        for param_tuple in args_params:
            all_params.extend(param_tuple)

        filter_predicate = expr.filter_predicate
        if filter_predicate:
            if isinstance(self, FilterClauseSupport) and self.supports_filter_clause():
                from ...expression.statements.filter_clause import FilterClause

                filter_expr = FilterClause(self, condition=filter_predicate)
                filter_clause_sql, filter_clause_params = self.format_filter_clause(filter_expr)
                func_call_sql += f" {filter_clause_sql}"
                all_params.extend(filter_clause_params)
            else:
                from ..exceptions import UnsupportedFeatureError

                raise UnsupportedFeatureError(
                    self.name,
                    "FILTER clause in aggregate functions",
                    "Use a CASE expression inside the aggregate function instead.",
                )

        window_spec = expr.window_spec
        if window_spec is not None:
            # Checked as a protocol, like the FILTER clause above: a dialect
            # that does not compose WindowFunctionSupport has neither the probe
            # nor the formatter, and must refuse the clause rather than fail
            # resolving a method.
            if not isinstance(self, WindowFunctionSupport) or not self.supports_window_functions():
                from ..exceptions import UnsupportedFeatureError

                raise UnsupportedFeatureError(self.name, "window functions")
            if isinstance(window_spec, str):
                # Reference to a named window definition.
                window_part = self.format_identifier(window_spec)
            else:
                window_spec_sql, window_spec_params = self.format_window_specification(window_spec)
                window_part = f"({window_spec_sql})" if window_spec_sql else "()"
                all_params.extend(window_spec_params)
            func_call_sql = f"{func_call_sql} OVER {window_part}"

        if expr.alias:
            func_call_sql = f"{func_call_sql} AS {self.format_identifier(expr.alias)}"

        return func_call_sql, tuple(all_params)

    def format_row_number_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ROW_NUMBER()``."""
        sql = f"{expr.function_name}()"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_rank_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``RANK()``."""
        sql = f"{expr.function_name}()"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_dense_rank_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``DENSE_RANK()``."""
        sql = f"{expr.function_name}()"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_json_objectagg_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``JSON_OBJECTAGG(key, value)``.

        Written here rather than through the shared aggregate formatter because
        this aggregate has two operands and that one expects the node's single
        ``operand``; ``DISTINCT`` does not apply either, since two distinct
        pairs are still distinct pairs.
        """
        key_sql, key_params = expr.operand.to_sql()
        value_sql, value_params = expr.entry_value.to_sql()
        sql = f"JSON_OBJECTAGG({key_sql}, {value_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(key_params) + tuple(value_params)

    def format_json_arrayagg_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``JSON_ARRAYAGG([DISTINCT] value)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"JSON_ARRAYAGG({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_absolute_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ABSOLUTE(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_round_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ROUND(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_ceil_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``CEIL(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_floor_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``FLOOR(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_truncate_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TRUNCATE(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_square_root_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SQUARE ROOT(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_power_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``POWER(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_exponential_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``EXPONENTIAL(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_logarithm_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``LOGARITHM(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_sine_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SINE(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_cosine_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``COSINE(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_tangent_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TANGENT(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_modulo_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``MODULO(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_sign_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SIGN(...)`` from the node's own operand list."""
        parts_sql, parts_params = [], []
        for operand in expr.arguments:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"{expr.function_name.upper()}({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_array_agg_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ARRAY_AGG([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"ARRAY_AGG({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_count_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``COUNT(*)`` or ``COUNT([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"COUNT({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_sum_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SUM([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"SUM({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_avg_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``AVG([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"AVG({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_min_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``MIN([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"MIN({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_max_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``MAX([DISTINCT] operand)``."""
        from rhosocial.activerecord.backend.expression.value_types import RowCountWildcard

        if isinstance(expr.operand, RowCountWildcard):
            operand_sql, operand_params = "*", ()
        else:
            operand_sql, operand_params = expr.operand.to_sql()
        distinct = "DISTINCT " if expr.distinct else ""
        sql = f"MAX({distinct}{operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_upper_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``UPPER(operand)``."""
        operand_sql, operand_params = expr.operand.to_sql()
        sql = f"UPPER({operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_lower_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``LOWER(operand)``."""
        operand_sql, operand_params = expr.operand.to_sql()
        sql = f"LOWER({operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_char_length_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``CHAR_LENGTH(operand)`` — the spelling here is ``LENGTH``.

        ``expr.unit`` is deliberately **not read**: it records which length
        semantics the caller asked for (characters / octets / bits), and this
        formatter writes the spelling the standard spelling uses. A backend
        whose ``LENGTH`` answers a different question (MySQL / ClickHouse
        count bytes, SQL Server counts UTF-16 units) overrides this entry
        point rather than having the core pick a unit for it.
        """
        operand_sql, operand_params = expr.operand.to_sql()
        sql = f"LENGTH({operand_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(operand_params)

    def format_current_user_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``CURRENT_USER``."""
        sql = "CURRENT_USER"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_session_user_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SESSION_USER``."""
        sql = "SESSION_USER"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_system_user_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SYSTEM_USER``."""
        sql = "SYSTEM_USER"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_declared_result(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format a declared-result annotation by formatting what it annotates.

        The node underneath is left exactly as it was: the statement was already
        correct and only the knowledge of what it yields was missing, so the SQL
        is the annotated node's SQL unchanged. An alias rides along, because a
        column given a name here is a name the caller asked for.
        """
        source_sql, source_params = expr.source.to_sql()
        # The annotated node need not carry an alias slot at all -- a Parameter,
        # for one, formats a value and has no name that could be aliased. Only
        # nodes that model a column-like surface expose ``alias``.
        source_alias = getattr(expr.source, "alias", None)
        if source_alias and not expr.alias:
            return source_sql, tuple(source_params)
        if expr.alias:
            return f"{source_sql} AS {self.format_identifier(expr.alias)}", tuple(source_params)
        return source_sql, tuple(source_params)

    def format_concat_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``CONCAT(a, b, ...)``.

        A backend whose ``CONCAT`` ignores NULL, or treats it as an empty
        string, overrides this: the standard says NULL, and ``||`` is the
        spelling to reach for when concatenating may skip an operand.
        """
        parts_sql, parts_params = [], []
        for operand in expr.operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"CONCAT({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_coalesce_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``COALESCE(a, b, ...)``."""
        parts_sql, parts_params = [], []
        for operand in expr.operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"COALESCE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_substring_expression(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SUBSTRING(text FROM start [FOR length])``.

        The base spells it as a plain call, which is what most backends accept
        and what the pre-node formatter produced. Backends wanting the
        standard's ``FROM`` / ``FOR`` keywords override this.
        """
        operands = [expr.target, expr.start, expr.length]
        if operands and operands[-1] is None:
            operands.pop()
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"SUBSTRING({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_overlay_expression(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``OVERLAY(text, replacement, start [, length])``."""
        operands = [expr.target, expr.replacement, expr.start, expr.length]
        if operands and operands[-1] is None:
            operands.pop()
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"OVERLAY({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_position_expression(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format the position of a substring, in whichever spelling was asked.

        The two spellings put the operands in opposite orders, which is the
        whole reason they are one node: ``STRPOS(haystack, needle)`` and
        ``POSITION(needle IN haystack)`` ask the same question and read it
        differently. The node always holds (haystack, needle); only this
        formatter knows which way round the SQL wants them.
        """
        haystack_sql, haystack_params = expr.haystack.to_sql()
        needle_sql, needle_params = expr.needle.to_sql()
        # Ordered as they are written, so the bind values follow the
        # placeholders: POSITION reverses the operands and must reverse the
        # parameters with them, or a two-literal call binds them swapped.
        if expr.spelling == "POSITION":
            args_sql, args_params = [needle_sql, haystack_sql], [needle_params, haystack_params]
        else:
            args_sql, args_params = [haystack_sql, needle_sql], [haystack_params, needle_params]
        sql = f"{expr.spelling}({', '.join(args_sql)})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        ordered_params: List[Any] = []
        for part in args_params:
            ordered_params.extend(part)
        return sql, tuple(ordered_params)

    def format_replace_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``REPLACE(text, pattern, replacement)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target, expr.pattern, expr.replacement):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"REPLACE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_initcap_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``INITCAP(text)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"INITCAP({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_left_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``LEFT(text, n)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target, expr.count):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"LEFT({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_right_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``RIGHT(text, n)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target, expr.count):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"RIGHT({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_reverse_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``REVERSE(text)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"REVERSE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_translate_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TRANSLATE(text, from, to)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target, expr.from_chars, expr.to_chars):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"TRANSLATE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_space_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``SPACE(n)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.count,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"SPACE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_chr_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``CHR(code)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.code,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"CHR({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_ascii_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ASCII(text)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"ASCII({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_octet_length_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``OCTET_LENGTH(text)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"OCTET_LENGTH({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_bit_length_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``BIT_LENGTH(text)``."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"BIT_LENGTH({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_to_char_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TO_CHAR(value[, format])`` -- text.

        The *format* operand is optional and its absence is the difference
        between a backend's default formatting and an explicit mask, so it is
        dropped from the SQL rather than sent as NULL.
        """
        operands = [expr.target]
        if expr.format is not None:
            operands.append(expr.format)
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"TO_CHAR({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_to_number_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TO_NUMBER(value[, format])`` -- a number."""
        operands = [expr.target]
        if expr.format is not None:
            operands.append(expr.format)
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"TO_NUMBER({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_to_date_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``TO_DATE(value[, format])`` -- a **date**.

        Not a timestamp: every backend's ``TO_DATE`` answers with a calendar
        date, and claiming a timestamp would offer time-of-day operations on a
        value that has none.
        """
        operands = [expr.target]
        if expr.format is not None:
            operands.append(expr.format)
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"TO_DATE({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_unnest_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``UNNEST(array)`` -- one row per element."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"UNNEST({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_array_length_function(self, expr: "bases.BaseExpression") -> "Tuple[str, tuple]":
        """Format ``ARRAY_LENGTH(array[, dimension])`` -- a count."""
        operands = [expr.target]
        if expr.dimension is not None:
            operands.append(expr.dimension)
        parts_sql, parts_params = [], []
        for operand in operands:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"ARRAY_LENGTH({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_json_build_object_function(
        self, expr: "bases.BaseExpression"
    ) -> "Tuple[str, tuple]":
        """Format ``JSON_BUILD_OBJECT(key, value, ...)`` -- pairs, in order."""
        parts_sql, parts_params = [], []
        for operand in expr.pairs:
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"JSON_BUILD_OBJECT({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)

    def format_json_array_elements_function(
        self, expr: "bases.BaseExpression"
    ) -> "Tuple[str, tuple]":
        """Format ``JSON_ARRAY_ELEMENTS(json)`` -- the array's elements, one per row."""
        parts_sql, parts_params = [], []
        for operand in (expr.target,):
            operand_sql, operand_params = operand.to_sql()
            parts_sql.append(operand_sql)
            parts_params.extend(operand_params)
        joined_sql = ", ".join(parts_sql)
        sql = f"JSON_ARRAY_ELEMENTS({joined_sql})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(parts_params)
