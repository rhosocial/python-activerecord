# src/rhosocial/activerecord/backend/dialect/mixins/set_operation.py
"""Set operation (UNION/INTERSECT/EXCEPT) formatting for the dialect layer.

Provides the capability probes and SQL formatting for compound queries that
combine two query sides. The node carries the operation as a **word form**
(``union`` / ``union_all`` / ``intersect`` / ``except``); this formatter maps
the word back to the SQL spelling and gates it behind the per-operation
probes.
"""
from typing import List, Tuple, TYPE_CHECKING

from ...expression.sources.query_sources import SetOperationKind

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.sources.query_sources import SetOperation
    from ...expression.statements import SetOperationStatement

#: Compound-SELECT word form -> the SQL keyword this dialect spells it with.
#: Keyed by the enum, so a word that is not one of the four cannot reach here
#: and a fifth operation cannot be added without saying what it formats as.
SET_OPERATION_KEYWORD = {
    SetOperationKind.UNION: "UNION",
    SetOperationKind.UNION_ALL: "UNION ALL",
    SetOperationKind.INTERSECT: "INTERSECT",
    SetOperationKind.EXCEPT: "EXCEPT",
}


class SetOperationMixin:
    """Mixin providing set operation support and SQL formatting.

    The capability probes default to False; dialects that support compound
    queries override the ones relevant to their syntax.
    """
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def supports_union(self) -> bool:
        """Whether UNION operation is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_union_all(self) -> bool:
        """Whether UNION ALL operation is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_intersect(self) -> bool:
        """Whether INTERSECT operation is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_except(self) -> bool:
        """Whether EXCEPT operation is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_set_operation_order_by(self) -> bool:
        """Whether a compound query accepts a trailing ORDER BY.

        Defaults to False; dialects that apply ORDER BY to the whole compound
        result override this.
        """
        return False

    def supports_set_operation_limit_offset(self) -> bool:
        """Whether a compound query accepts a trailing LIMIT/OFFSET.

        Defaults to False; dialects that apply LIMIT/OFFSET to the whole
        compound result override this.
        """
        return False

    def supports_set_operation_for_update(self) -> bool:
        """Whether a locking clause may be used with a compound query.

        Defaults to False. PostgreSQL forbids locking clauses both for a
        UNION result and for any input of a UNION/INTERSECT/EXCEPT.
        """
        return False

    def supports_set_operation_parenthesized_arms(self) -> bool:
        """Whether compound arms may be parenthesised.

        Defaults to False. A dialect that can write ``(SELECT ...) UNION
        (SELECT ...)`` returns True and may carry per-arm ORDER BY/LIMIT/
        locking clauses; a dialect whose compound grammar has no parenthesised
        arms refuses those clauses instead of formatting invalid SQL.
        """
        return False

    def set_operation_keyword(self, op: SetOperationKind) -> str:
        """The SQL keyword spelling this dialect uses for *op*.

        One hook shared by the binary-source and statement formatters so a
        backend that spells an operation differently overrides one method and
        both shapes follow.
        """
        return SET_OPERATION_KEYWORD[op]

    def format_set_operation(self, expr: "SetOperation") -> "Tuple[str, tuple]":
        """Format a set operation node (UNION, INTERSECT, EXCEPT).

        Args:
            expr: The node exposing ``op`` (a word form), ``left`` and
                ``right``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: The dialect does not support the
                requested operation (the per-operation probe said no).
            ValueError: An arm carries a clause (ORDER BY, LIMIT/OFFSET or
                FOR UPDATE) the dialect cannot place on a compound arm.
        """
        from ..exceptions import UnsupportedFeatureError
        from ...expression.sources.query_sources import SetOperation
        from ...expression.statements.dql import QueryStatement

        keyword = self.set_operation_keyword(expr.op)
        probe = {
            SetOperationKind.UNION: self.supports_union,
            SetOperationKind.UNION_ALL: self.supports_union_all,
            SetOperationKind.INTERSECT: self.supports_intersect,
            SetOperationKind.EXCEPT: self.supports_except,
        }[expr.op]
        if not probe():
            raise UnsupportedFeatureError(
                self.name,
                f"{keyword} operation",
                f"{self.name} does not support {keyword}.",
            )

        parenthesized = self.supports_set_operation_parenthesized_arms()
        formatted: List[str] = []
        params: List[object] = []
        for index, arm in enumerate((expr.left, expr.right)):
            clauses: List[str] = []
            if isinstance(arm, QueryStatement):
                if arm.order_by is not None:
                    clauses.append("ORDER BY")
                if arm.limit_offset is not None:
                    clauses.append("LIMIT/OFFSET")
                if arm.for_update is not None:
                    clauses.append("FOR UPDATE")
            if clauses:
                if "FOR UPDATE" in clauses and not self.supports_set_operation_for_update():
                    raise ValueError(
                        f"Set operation arm {index} carries FOR UPDATE, which "
                        f"{self.name} does not support inside a compound query."
                    )
                if not parenthesized:
                    raise ValueError(
                        f"Set operation arm {index} carries {' and '.join(clauses)}, "
                        f"and {self.name} cannot parenthesise set operation arms."
                    )
            arm_sql, arm_params = arm.to_sql()
            if clauses or (isinstance(arm, SetOperation) and parenthesized):
                arm_sql = f"({arm_sql})"
            formatted.append(arm_sql)
            params.extend(arm_params)

        base_sql = f"{formatted[0]} {keyword} {formatted[1]}"
        return base_sql, tuple(params)

    def format_set_operation_statement(
        self, expr: "SetOperationStatement"
    ) -> "Tuple[str, tuple]":
        """Format a compound SELECT: its parts joined by the operator word.

        The only text this method contributes is the keyword itself, mapped
        from the node's word form through :meth:`set_operation_keyword`, so
        one spelling of ``UNION ALL`` exists in the tree and one in the
        dialect. Everything else is already formatted: each part is a real
        query statement and formats through its own ``format_query_statement``,
        keeping the projection, the identifiers and the bind parameters of
        every arm on the side that owns them.

        A part carrying ORDER BY / LIMIT/OFFSET / FOR UPDATE is parenthesised
        when the dialect supports parenthesised arms; otherwise the formatter
        raises before spelling anything. Statement-level ``order_by`` and
        ``limit_offset`` are appended after the compound result behind their
        capability probes.

        Args:
            expr: The node exposing ``op`` (a word form), ``parts`` and the
                optional trailing ``order_by`` / ``limit_offset`` clauses.

        Returns:
            Tuple of (SQL string, parameters tuple), the parameters
            concatenated in part order, then trailing-clause parameters.

        Raises:
            UnsupportedFeatureError: The dialect does not support the
                requested operation or the trailing clause.
            ValueError: A part carries a clause the dialect cannot place on a
                compound arm.
        """
        from ..exceptions import UnsupportedFeatureError
        from ...expression.statements.dql import QueryStatement

        if self.strict_validation:
            expr.validate(strict=True)

        keyword = self.set_operation_keyword(expr.op)
        probe = {
            SetOperationKind.UNION: self.supports_union,
            SetOperationKind.UNION_ALL: self.supports_union_all,
            SetOperationKind.INTERSECT: self.supports_intersect,
            SetOperationKind.EXCEPT: self.supports_except,
        }[expr.op]
        if not probe():
            raise UnsupportedFeatureError(
                self.name,
                f"{keyword} operation",
                f"{self.name} does not support {keyword}.",
            )
        if expr.order_by is not None and not self.supports_set_operation_order_by():
            raise UnsupportedFeatureError(
                self.name,
                "ORDER BY on set operation",
                f"{self.name} does not support ORDER BY on a compound query.",
            )
        if expr.limit_offset is not None and not self.supports_set_operation_limit_offset():
            raise UnsupportedFeatureError(
                self.name,
                "LIMIT/OFFSET on set operation",
                f"{self.name} does not support LIMIT/OFFSET on a compound query.",
            )

        parenthesized = self.supports_set_operation_parenthesized_arms()
        is_compound = len(expr.parts) > 1
        formatted: List[str] = []
        params: List[object] = []
        for index, part in enumerate(expr.parts):
            clauses: List[str] = []
            if isinstance(part, QueryStatement):
                if part.order_by is not None:
                    clauses.append("ORDER BY")
                if part.limit_offset is not None:
                    clauses.append("LIMIT/OFFSET")
                if part.for_update is not None:
                    clauses.append("FOR UPDATE")
            if clauses and is_compound:
                if "FOR UPDATE" in clauses and not self.supports_set_operation_for_update():
                    raise ValueError(
                        f"Set operation arm {index} carries FOR UPDATE, which "
                        f"{self.name} does not support inside a compound query."
                    )
                if not parenthesized:
                    raise ValueError(
                        f"Set operation arm {index} carries {' and '.join(clauses)}, "
                        f"and {self.name} cannot parenthesise set operation arms."
                    )
            part_sql, part_params = part.to_sql()
            if clauses and is_compound:
                part_sql = f"({part_sql})"
            formatted.append(part_sql)
            params.extend(part_params)

        sql = f" {keyword} ".join(formatted)
        if expr.order_by is not None:
            order_sql, order_params = expr.order_by.to_sql()
            if order_sql:
                sql = f"{sql} {order_sql}"
                params.extend(order_params)
        if expr.limit_offset is not None:
            limit_sql, limit_params = expr.limit_offset.to_sql()
            if limit_sql:
                sql = f"{sql} {limit_sql}"
                params.extend(limit_params)
        return sql, tuple(params)
