# src/rhosocial/activerecord/backend/dialect/mixins/merge.py
"""Dialect mixin for MERGE statements.

Declares MERGE support and formats the MERGE statement together with its
WHEN [NOT] MATCHED action clauses.
"""
from typing import Any, List, Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.statements import MergeAction
from ...expression.objects import Table
from .partition_selection import PartitionSelectionMixin


if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import MergeStatement


class MergeMixin(PartitionSelectionMixin):
    """Mixin for MERGE statement support.

    Dialects advertise support through :meth:`supports_merge_statement`;
    :meth:`format_merge_statement` renders the statement and dispatches each
    WHEN clause to :meth:`format_merge_action`.
    """

    __capability_group__ = "merge_statement"
    __capability_gate__ = "validate_merge_statement_supported"

    def supports_merge_statement(self) -> bool:
        """Whether MERGE statement is supported. Defaults to False."""
        return False

    def validate_merge_statement_supported(self, expr: "MergeStatement") -> bool:
        """One check: MERGE is supported. Returns True or raises."""
        if not self.supports_merge_statement():
            raise UnsupportedFeatureError(
                self.name, "MERGE statement",
                f"{self.name} does not support MERGE statements."
            )
        return True

    def format_merge_statement(self, expr: "MergeStatement") -> Tuple[str, tuple]:
        """Format a MERGE statement into dialect SQL.

        Args:
            expr: The MergeStatement node with target table, source, ON
                condition, and the matched/not-matched action lists.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``MergeStatement.target_table`` is not a Table. Another
            object kind would have had its own name rendered as the merge target.
            UnsupportedFeatureError: If the dialect does not support MERGE.
        """
        if not isinstance(expr.target_table, Table):
            raise TypeError(
                f"MergeStatement.target_table must be a Table, "
                f"got {type(expr.target_table).__name__}"
            )
        self.validate_merge_statement_supported(expr)
        all_params: List[Any] = []
        target_sql, target_params = expr.target_table.to_sql()
        all_params.extend(target_params)
        if expr.partition is not None:
            partition_sql, partition_params = self.format_merge_partition_selection(
                expr.partition
            )
            target_sql = f"{target_sql} {partition_sql}"
            all_params.extend(partition_params)
        source_sql, source_params = expr.source.to_sql()
        all_params.extend(source_params)
        on_sql, on_params = expr.on_condition.to_sql()
        all_params.extend(on_params)

        merge_sql_parts = [f"MERGE INTO {target_sql}", f"USING {source_sql}", f"ON {on_sql}"]

        for action in expr.when_matched:
            action.matched = "WHEN MATCHED"
            action_sql, action_params = self.format_merge_action(action)
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        for action in expr.when_not_matched:
            action.matched = "WHEN NOT MATCHED"
            action_sql, action_params = self.format_merge_action(action)
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        for action in expr.when_not_matched_by_source:
            action.matched = "WHEN NOT MATCHED BY SOURCE"
            action_sql, action_params = self.format_merge_action(action)
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        return " ".join(merge_sql_parts), tuple(all_params)

    def format_merge_action(self, expr: "MergeAction") -> Tuple[str, tuple]:
        """Format a single WHEN [NOT] MATCHED action clause.

        The ``matched`` context (e.g. ``"WHEN MATCHED"``) is read from
        ``expr.matched``, set by the caller before dispatching.

        Args:
            expr: The MergeAction node describing the match context, optional
                condition, action type, and assignments.

        Returns:
            Tuple of (SQL string, parameters tuple) for the action clause.
        """
        from ...expression.statements import MergeActionType

        self.validate_merge_statement_supported(expr)
        all_params: List[Any] = []
        parts = [expr.matched]
        if expr.condition is not None:
            cond_sql, cond_params = expr.condition.to_sql()
            parts.append(f"AND {cond_sql}")
            all_params.extend(cond_params)

        if expr.action_type == MergeActionType.UPDATE:
            assignments = []
            for col, as_expr in expr.assignments.items():
                as_sql, as_params = as_expr.to_sql()
                assignments.append(f"{self.format_identifier(col)} = {as_sql}")
                all_params.extend(as_params)
            parts.append(f"THEN UPDATE SET {', '.join(assignments)}")
        elif expr.action_type == MergeActionType.DELETE:
            parts.append("THEN DELETE")
        elif expr.action_type == MergeActionType.INSERT:
            insert_cols, insert_vals = [], []
            for col, val_expr in expr.assignments.items():
                insert_cols.append(self.format_identifier(col))
                val_sql, val_params = val_expr.to_sql()
                insert_vals.append(val_sql)
                all_params.extend(val_params)
            if insert_cols:
                parts.append(f"THEN INSERT ({', '.join(insert_cols)}) VALUES ({', '.join(insert_vals)})")
            else:
                parts.append("THEN INSERT DEFAULT VALUES")
        return " ".join(parts), tuple(all_params)
