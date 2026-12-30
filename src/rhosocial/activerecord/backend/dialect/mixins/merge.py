# src/rhosocial/activerecord/backend/dialect/mixins/merge.py
"""Dialect mixin for MERGE statements.

Declares MERGE support and formats the MERGE statement together with its
WHEN [NOT] MATCHED action clauses.

The branch/action matrix is checked here, once, so an action no engine accepts
in a given branch is refused by name instead of being spelled into SQL. Two
optional facts have their own switches: whether a branch may say ``DO
NOTHING`` and whether the statement has a ``WHEN NOT MATCHED BY SOURCE`` branch
at all.
"""
from typing import List, Optional, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.statements import (
    MergeAction,
    MergeActionType,
)
from ...expression.objects import Table


if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import MergeStatement


#: The branch contexts a MERGE action can be rendered in, and the actions each
#: accepts. ``WHEN NOT MATCHED`` and ``WHEN NOT MATCHED BY TARGET`` are the same
#: branch; the second spelling is the explicit one T-SQL prefers.
MATCHED_CONTEXT = "WHEN MATCHED"
NOT_MATCHED_CONTEXT = "WHEN NOT MATCHED"
NOT_MATCHED_BY_TARGET_CONTEXT = "WHEN NOT MATCHED BY TARGET"
NOT_MATCHED_BY_SOURCE_CONTEXT = "WHEN NOT MATCHED BY SOURCE"

ACTIONS_BY_CONTEXT = {
    MATCHED_CONTEXT: (
        MergeActionType.UPDATE,
        MergeActionType.DELETE,
        MergeActionType.DO_NOTHING,
    ),
    NOT_MATCHED_CONTEXT: (
        MergeActionType.INSERT,
        MergeActionType.DO_NOTHING,
    ),
    NOT_MATCHED_BY_TARGET_CONTEXT: (
        MergeActionType.INSERT,
        MergeActionType.DO_NOTHING,
    ),
    NOT_MATCHED_BY_SOURCE_CONTEXT: (
        MergeActionType.UPDATE,
        MergeActionType.DELETE,
        MergeActionType.DO_NOTHING,
    ),
}


class MergeMixin:
    """Mixin for MERGE statement support.

    Dialects advertise support through :meth:`supports_merge_statement`;
    :meth:`format_merge_statement` renders the statement and dispatches each
    WHEN clause to :meth:`format_merge_action`.
    """

    __capability_group__ = "merge_statement"
    __capability_gate__ = "validate_merge_statement_gate"

    def supports_merge_statement(self) -> bool:
        """Whether MERGE statement is supported. Defaults to False."""
        return False

    def supports_merge_do_nothing(self) -> bool:
        """Whether a WHEN branch may end in ``DO NOTHING``.

        Defaults to False. PostgreSQL's MERGE has this action in every branch;
        SQL Server, Oracle, Snowflake, BigQuery and Firebird have no such
        action at all.
        """
        return False

    def supports_merge_when_not_matched_by_source(self) -> bool:
        """Whether the statement has a ``WHEN NOT MATCHED BY SOURCE`` branch.

        Defaults to False. SQL Server, BigQuery and Firebird 5 have the branch;
        Oracle and Snowflake do not. PostgreSQL gained it in version 17.
        """
        return False

    def validate_merge_statement_gate(self, expr: "MergeStatement") -> bool:
        """One check: MERGE is supported. Returns True or raises."""
        if not self.supports_merge_statement():
            raise UnsupportedFeatureError(
                self.name,
                "MERGE statement",
                f"{self.name} does not support MERGE statements.",
            )
        return True

    def validate_merge_statement_supported(self, expr: "MergeStatement") -> bool:
        """The protocol-era spelling of :meth:`validate_merge_statement_gate`."""
        return self.validate_merge_statement_gate(expr)

    def validate_merge_do_nothing(self, expr: MergeAction) -> bool:
        """One check: the dialect's MERGE can say ``DO NOTHING``."""
        if not self.supports_merge_do_nothing():
            raise UnsupportedFeatureError(
                self.name,
                "MERGE ... THEN DO NOTHING",
                "This dialect's MERGE grammar has no DO NOTHING action; choose "
                "the branch's UPDATE, DELETE or INSERT action instead.",
            )
        return True

    def validate_merge_when_not_matched_by_source(
        self, expr: "MergeStatement"
    ) -> bool:
        """One check: the statement may carry a BY SOURCE branch."""
        if not self.supports_merge_when_not_matched_by_source():
            raise UnsupportedFeatureError(
                self.name,
                "MERGE ... WHEN NOT MATCHED BY SOURCE",
                "This dialect's MERGE grammar has no WHEN NOT MATCHED BY "
                "SOURCE branch.",
            )
        return True

    def validate_merge_action(self, expr: MergeAction, matched: str) -> bool:
        """One check: the action is legal in the branch it is rendered in.

        Raises:
            ValueError: ``matched`` is not a branch context, or the action
                carries assignments its action does not take.
            UnsupportedFeatureError: the branch's grammar does not accept this
                action, or the action is DO NOTHING and the dialect has none.
        """
        allowed = ACTIONS_BY_CONTEXT.get(matched)
        if allowed is None:
            raise ValueError(
                f"Unknown MERGE branch context {matched!r}; expected one of "
                f"{', '.join(ACTIONS_BY_CONTEXT)}."
            )
        if expr.action_type not in allowed:
            raise UnsupportedFeatureError(
                self.name,
                f"MERGE ... {matched} THEN {expr.action_type.value}",
                f"A {matched} branch accepts only "
                f"{', '.join(action.value for action in allowed)}.",
            )
        if expr.action_type is MergeActionType.DO_NOTHING:
            if expr.assignments:
                raise ValueError("A DO NOTHING action takes no assignments.")
            return self.validate_merge_do_nothing(expr)
        if expr.action_type is MergeActionType.DELETE:
            if expr.assignments:
                raise ValueError("A DELETE action takes no assignments.")
            return True
        if expr.action_type is MergeActionType.UPDATE and not expr.assignments:
            raise ValueError("An UPDATE action requires at least one assignment.")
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
            UnsupportedFeatureError: If the dialect does not support MERGE, a
                requested branch, or DO NOTHING.
        """
        if not isinstance(expr.target_table, Table):
            raise TypeError(
                f"MergeStatement.target_table must be a Table, "
                f"got {type(expr.target_table).__name__}"
            )
        self.validate_merge_statement_gate(expr)
        if expr.when_not_matched_by_source:
            self.validate_merge_when_not_matched_by_source(expr)

        all_params: List[object] = []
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
            action_sql, action_params = self.format_merge_action(action, MATCHED_CONTEXT)
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        for action in expr.when_not_matched:
            action_sql, action_params = self.format_merge_action(
                action, NOT_MATCHED_CONTEXT
            )
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        for action in expr.when_not_matched_by_source:
            action_sql, action_params = self.format_merge_action(
                action, NOT_MATCHED_BY_SOURCE_CONTEXT
            )
            merge_sql_parts.append(action_sql)
            all_params.extend(action_params)

        return " ".join(merge_sql_parts), tuple(all_params)

    def format_merge_action(
        self, expr: MergeAction, matched: Optional[str] = None
    ) -> Tuple[str, tuple]:
        """Format a single WHEN [NOT] MATCHED action clause.

        Args:
            expr: The MergeAction node describing the optional condition, the
                action type, and the assignments.
            matched: The branch context (``"WHEN MATCHED"`` and so on). The
                statement formatter passes it explicitly; a direct caller may
                leave it out when the node already carries ``expr.matched``.

        Returns:
            Tuple of (SQL string, parameters tuple) for the action clause.

        Raises:
            ValueError: No branch context is available, or the action carries
                assignments it does not take.
            UnsupportedFeatureError: The dialect cannot run that action in that
                branch (or has no DO NOTHING).
        """
        context = matched if matched is not None else expr.matched
        if context is None:
            raise ValueError(
                "A MERGE action needs its branch context; pass the branch name "
                "to format_merge_action or set MergeAction.matched."
            )
        self.validate_merge_statement_gate(expr)
        self.validate_merge_action(expr, context)

        all_params: List[object] = []
        parts = [context]
        if expr.condition is not None:
            cond_sql, cond_params = expr.condition.to_sql()
            parts.append(f"AND {cond_sql}")
            all_params.extend(cond_params)

        if expr.action_type is MergeActionType.UPDATE:
            assignments = []
            for col, as_expr in expr.assignments.items():
                as_sql, as_params = as_expr.to_sql()
                assignments.append(f"{self.format_identifier(col)} = {as_sql}")
                all_params.extend(as_params)
            parts.append(f"THEN UPDATE SET {', '.join(assignments)}")
        elif expr.action_type is MergeActionType.DELETE:
            parts.append("THEN DELETE")
        elif expr.action_type is MergeActionType.DO_NOTHING:
            parts.append("THEN DO NOTHING")
        elif expr.action_type is MergeActionType.INSERT:
            insert_cols, insert_vals = [], []
            for col, val_expr in expr.assignments.items():
                insert_cols.append(self.format_identifier(col))
                val_sql, val_params = val_expr.to_sql()
                insert_vals.append(val_sql)
                all_params.extend(val_params)
            if insert_cols:
                parts.append(
                    f"THEN INSERT ({', '.join(insert_cols)}) VALUES ({', '.join(insert_vals)})"
                )
            else:
                parts.append("THEN INSERT DEFAULT VALUES")
        return " ".join(parts), tuple(all_params)
