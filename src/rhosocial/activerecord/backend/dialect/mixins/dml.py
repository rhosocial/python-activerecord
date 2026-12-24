# .../mixins/dml.py
"""Base DML rendering mixin. Returning lives in its own mixin."""

from typing import TYPE_CHECKING, Tuple, List, Any
from ..exceptions import UnsupportedFeatureError
from ...expression.bases.bases import BaseExpression
from ...expression.objects import Table
from ..protocols.query.insert_or_clause import InsertOrClauseSupport
from .partition_selection import PartitionSelectionMixin
from .returning_mixin import ReturningMixin

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements.dml import (
        DefaultValuesSource,
        DeleteStatement,
        InsertStatement,
        SelectSource,
        UpdateStatement,
        ValuesSource,
    )

class DMLMixin(ReturningMixin, PartitionSelectionMixin):
        __capability_kind__ = "container"

        def format_insert_statement(self, expr: "InsertStatement") -> Tuple[str, tuple]:
            """Format an INSERT statement.

            Args:
                expr: The InsertStatement to render.

            Returns:
                A ``(sql, params)`` tuple of the statement text and its bind
                parameters.

            Raises:
                TypeError: ``InsertStatement.into`` is not a Table. Another object kind
                would have had its own name rendered as the INTO target.
                UnsupportedFeatureError: If a RETURNING clause is requested but the
                    dialect does not support it.
            """
            if not isinstance(expr.into, Table):
                raise TypeError(
                    f"InsertStatement.into must be a Table, "
                    f"got {type(expr.into).__name__}"
                )
            from ..exceptions import UnsupportedFeatureError
            if self.strict_validation:
                expr.validate(strict=True)
            # ``or_replace`` / ``or_ignore`` are spellings of a semantic, not
            # decoration: a plain ``INSERT`` does not mean the same thing. A
            # dialect that cannot spell the requested modifier refuses the
            # statement here instead of rendering a statement the caller did
            # not ask for.
            if expr.or_replace or expr.or_ignore:
                modifier = "INSERT OR REPLACE" if expr.or_replace else "INSERT OR IGNORE"
                support = self if isinstance(self, InsertOrClauseSupport) else None
                supported = bool(
                    support is not None
                    and (
                        support.supports_insert_or_replace()
                        if expr.or_replace
                        else support.supports_insert_or_ignore()
                    )
                )
                if not supported:
                    raise UnsupportedFeatureError(
                        self.name,
                        modifier,
                        suggestion=(
                            "Use OnConflictClause for the portable "
                            "insert-if-absent / upsert form."
                        ),
                    )
            all_params: List[Any] = []
            table_sql, table_params = expr.into.to_sql()
            all_params.extend(table_params)
            if expr.partition is not None:
                partition_sql, partition_params = self.format_insert_partition_selection(
                    expr.partition
                )
                table_sql = f"{table_sql} {partition_sql}"
                all_params.extend(partition_params)
            columns_sql = ""
            if expr.columns:
                columns_sql = "(" + ", ".join([self.format_identifier(c) for c in expr.columns]) + ")"
            source_sql, source_params = expr.source.to_sql()
            all_params.extend(source_params)
            sql = f"INSERT INTO {table_sql} {columns_sql} {source_sql}".strip()
            if expr.on_conflict:
                conflict_sql, conflict_params = self.format_on_conflict_clauses(expr)
                sql += f" {conflict_sql}"
                all_params.extend(conflict_params)
            if expr.returning:
                if not self.supports_returning_insert():
                    raise UnsupportedFeatureError(
                        self.name,
                        "RETURNING clause in INSERT",
                        "This dialect does not support RETURNING in INSERT statements.",
                    )
                returning_sql, returning_params = self.format_insert_returning_clause(
                    expr.returning
                )
                sql += f" {returning_sql}"
                all_params.extend(returning_params)
            return sql, tuple(all_params)

        def format_insert_values_source(self, expr: "ValuesSource") -> Tuple[str, tuple]:
            """Render a ``VALUES`` list as an INSERT's data source.

            A cell is either an expression (rendered through its own ``to_sql()``)
            or a plain host value, which becomes a bind parameter directly -- the
            node stores what the caller gave it and this formatter decides how each
            cell renders. A bare value's driver compatibility is the caller's
            concern: a scalar always binds, and an object the driver rejects
            surfaces at ``execute`` rather than being silently re-rendered here.

            Args:
                expr: The :class:`ValuesSource` holding the rows to insert.

            Returns:
                A ``(sql, params)`` tuple; the placeholders in ``sql`` line up with
                the parameters in the order the rows and columns are written.
            """
            rows_sql: List[str] = []
            all_params: List[Any] = []
            for row in expr.values_list:
                cells_sql, cell_params = [], []
                for value in row:
                    if isinstance(value, BaseExpression):
                        cell_sql, value_params = value.to_sql()
                    else:
                        cell_sql, value_params = self.p(), (value,)
                    cells_sql.append(cell_sql)
                    cell_params.extend(value_params)
                rows_sql.append(f"({', '.join(cells_sql)})")
                all_params.extend(cell_params)
            return "VALUES " + ", ".join(rows_sql), tuple(all_params)

        def format_insert_select_source(self, expr: "SelectSource") -> Tuple[str, tuple]:
            """Render the query an INSERT selects its rows from.

            Args:
                expr: The :class:`SelectSource` carrying the query.

            Returns:
                The query's own ``(sql, params)``.
            """
            return expr.select_query.to_sql()

        def format_insert_default_values_source(self, expr: "DefaultValuesSource") -> Tuple[str, tuple]:
            """Render the ``DEFAULT VALUES`` keyword.

            Args:
                expr: The :class:`DefaultValuesSource`; it carries nothing, and the
                    keyword is the whole of it.

            Returns:
                ``("DEFAULT VALUES", ())``.
            """
            return "DEFAULT VALUES", ()

        def format_on_conflict_clauses(self, expr: "InsertStatement") -> Tuple[str, tuple]:
            """Format one or more ON CONFLICT clauses, gated by support switches.

            Args:
                expr: InsertStatement carrying ``on_conflict`` (list of clauses or None).

            Returns:
                Tuple of (SQL string, parameters tuple). Returns ("", ()) when no
                clauses are present.

            Raises:
                UnsupportedFeatureError: If ON CONFLICT is not supported by the
                    dialect, or if multiple clauses are given but the dialect
                    allows only one.
            """
            if not expr.on_conflict:
                return "", ()
            if not self.supports_on_conflict_clause():
                raise UnsupportedFeatureError(
                    self.name,
                    "ON CONFLICT clause in INSERT",
                    "This dialect does not support ON CONFLICT style clauses in "
                    "INSERT; use the backend-specific upsert mechanism instead.",
                )
            if len(expr.on_conflict) > 1 and not self.supports_multiple_on_conflict_clauses():
                raise UnsupportedFeatureError(
                    self.name,
                    "multiple ON CONFLICT clauses in INSERT",
                    "This dialect supports at most one ON CONFLICT clause per "
                    "INSERT statement.",
                )
            parts: List[str] = []
            params: List[Any] = []
            for clause in expr.on_conflict:
                clause_sql, clause_params = clause.to_sql()
                parts.append(clause_sql)
                params.extend(clause_params)
            return " ".join(parts), tuple(params)

        def format_update_statement(self, expr: "UpdateStatement") -> Tuple[str, tuple]:
            """Format an UPDATE statement.

            Args:
                expr: The UpdateStatement to render.

            Returns:
                A ``(sql, params)`` tuple of the statement text and its bind
                parameters.

            Raises:
                TypeError: ``UpdateStatement.table`` is not a Table. Another object
                kind would have had its own name rendered as the UPDATE target.
                UnsupportedFeatureError: If a partition selection or a RETURNING
                    clause is requested but the dialect does not support it.
            """
            return self._format_update_statement(expr, partition_after_set=False)

        def _format_update_statement(
            self, expr: "UpdateStatement", *, partition_after_set: bool
        ) -> Tuple[str, tuple]:
            """Render UPDATE, placing the partition clause where *partition_after_set* says.

            A helper, not a capability member: the dialects that spell the
            partition clause after the SET list (ClickHouse) override the public
            formatter and call this with ``True``.
            """
            if not isinstance(expr.table, Table):
                raise TypeError(
                    f"UpdateStatement.table must be a Table, "
                    f"got {type(expr.table).__name__}"
                )
            from ..exceptions import UnsupportedFeatureError
            from ...expression.statements import QueryStatement
            all_params: List[Any] = []
            table_sql, table_params = expr.table.to_sql()
            all_params.extend(table_params)
            partition_sql = ""
            partition_params: tuple = ()
            if expr.partition is not None:
                partition_sql, partition_params = self.format_update_partition_selection(
                    expr.partition
                )
                if not partition_after_set:
                    table_sql = f"{table_sql} {partition_sql}"
                    all_params.extend(partition_params)
                    partition_params = ()
            assignment_parts = []
            for col, e in expr.assignments.items():
                col_sql = self.format_identifier(col)
                expr_sql, expr_params = e.to_sql()
                assignment_parts.append(f"{col_sql} = {expr_sql}")
                all_params.extend(expr_params)
            if partition_after_set:
                all_params.extend(partition_params)
            current_sql = f"UPDATE {table_sql} SET {', '.join(assignment_parts)}"
            if partition_after_set and partition_sql:
                current_sql = f"{current_sql} {partition_sql}"
            if expr.from_:
                from_sql_parts = []
                from_params: List[Any] = []

                def _fmt_from(source):
                    """Render a single FROM source and return ``(sql, params)``.

                    Handles raw table names, subqueries, and general expressions.
                    """
                    if isinstance(source, str):
                        return self.format_identifier(source), []
                    if isinstance(source, QueryStatement):
                        s_sql, s_params = source.to_sql()
                        return f"({s_sql})", list(s_params)
                    if isinstance(source, BaseExpression):
                        s_sql, s_params = source.to_sql()
                        return s_sql, list(s_params)
                    raise TypeError(f"Unsupported FROM source type: {type(source)}")

                if isinstance(expr.from_, list):
                    for source_item in expr.from_:
                        item_sql, item_params = _fmt_from(source_item)
                        from_sql_parts.append(item_sql)
                        from_params.extend(item_params)
                    current_sql += f" FROM {', '.join(from_sql_parts)}"
                    all_params.extend(from_params)
                else:
                    from_expr_sql, from_expr_params = _fmt_from(expr.from_)
                    current_sql += f" FROM {from_expr_sql}"
                    all_params.extend(from_expr_params)
            if expr.where:
                where_sql, where_params = expr.where.to_sql()
                current_sql += f" {where_sql}"
                all_params.extend(where_params)
            if expr.returning:
                if not self.supports_returning_update():
                    raise UnsupportedFeatureError(
                        self.name,
                        "RETURNING clause in UPDATE",
                        "This dialect does not support RETURNING in UPDATE statements.",
                    )
                returning_sql, returning_params = self.format_update_returning_clause(
                    expr.returning
                )
                current_sql += f" {returning_sql}"
                all_params.extend(returning_params)
            return current_sql, tuple(all_params)

        def format_delete_statement(self, expr: "DeleteStatement") -> Tuple[str, tuple]:
            """Format a DELETE statement.

            Args:
                expr: The DeleteStatement to render.

            Returns:
                A ``(sql, params)`` tuple of the statement text and its bind
                parameters.

            Raises:
                TypeError: An entry of ``DeleteStatement.tables`` is not a Table.
                Another object kind would have had its own name rendered after DELETE
                FROM.
                UnsupportedFeatureError: If a RETURNING clause is requested but the
                    dialect does not support it.
            """
            for position, entry in enumerate(expr.tables):
                if not isinstance(entry, Table):
                    raise TypeError(
                        f"DeleteStatement.tables must hold Table instances, "
                        f"got {type(entry).__name__} at position {position}"
                    )
            from ..exceptions import UnsupportedFeatureError
            from ...expression.statements import QueryStatement
            if self.strict_validation:
                expr.validate(strict=True)
            if expr.partition is not None and len(expr.tables) != 1:
                raise ValueError(
                    "a partition selection addresses one table, but this DELETE "
                    f"names {len(expr.tables)}"
                )
            all_params: List[Any] = []
            table_sql_parts = []
            for table_expr in expr.tables:
                table_sql, table_params = table_expr.to_sql()
                table_sql_parts.append(table_sql)
                all_params.extend(table_params)
            tables_sql = ", ".join(table_sql_parts)
            if expr.partition is not None:
                partition_sql, partition_params = self.format_delete_partition_selection(
                    expr.partition
                )
                tables_sql = f"{tables_sql} {partition_sql}"
                all_params.extend(partition_params)
            current_sql = f"DELETE FROM {tables_sql}"
            if expr.using:
                using_sql_parts = []
                using_params: List[Any] = []

                def _fmt_using(source):
                    """Render a single USING source and return ``(sql, params)``.

                    Handles raw names, subqueries, general expressions, and other
                    values (stringified as a fallback).
                    """
                    if isinstance(source, str):
                        return self.format_identifier(source), []
                    if isinstance(source, QueryStatement):
                        s_sql, s_params = source.to_sql()
                        return f"({s_sql})", list(s_params)
                    if isinstance(source, BaseExpression):
                        s_sql, s_params = source.to_sql()
                        return s_sql, list(s_params)
                    return str(source), []

                if isinstance(expr.using, list):
                    for source_item in expr.using:
                        item_sql, item_params = _fmt_using(source_item)
                        using_sql_parts.append(item_sql)
                        using_params.extend(item_params)
                    current_sql += f" USING {', '.join(using_sql_parts)}"
                    all_params.extend(using_params)
                else:
                    using_expr_sql, using_expr_params = _fmt_using(expr.using)
                    current_sql += f" USING {using_expr_sql}"
                    all_params.extend(using_params)
            if expr.where:
                where_sql, where_params = expr.where.to_sql()
                current_sql += f" {where_sql}"
                all_params.extend(where_params)
            if expr.returning:
                if not self.supports_returning_delete():
                    raise UnsupportedFeatureError(
                        self.name,
                        "RETURNING clause in DELETE",
                        "This dialect does not support RETURNING in DELETE statements.",
                    )
                returning_sql, returning_params = self.format_delete_returning_clause(
                    expr.returning
                )
                current_sql += f" {returning_sql}"
                all_params.extend(returning_params)
            return current_sql, tuple(all_params)
