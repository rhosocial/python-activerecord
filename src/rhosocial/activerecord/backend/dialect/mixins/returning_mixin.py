# .../mixins/returning_mixin.py
"""RETURNING support split by statement domain.

A ``RETURNING`` clause is one shape, but the capability that admits it is
decided per statement: an engine may accept it on INSERT and refuse it on
UPDATE. The group vocabulary therefore has three domains -- ``returning_insert``,
``returning_update`` and ``returning_delete`` -- each with its own gate switch
(``supports_returning_insert`` / ``supports_returning_update`` /
``supports_returning_delete``), gate validator and formatter.

The clause's shared options (expressions, alias, wildcard, OLD/NEW, INTO and
single-row) are not per-statement, so they live in
:class:`ReturningOptionsMixin`, a container group named ``returning``. The
rendering logic itself is a private helper, not a fourth formatter: the three
domain formatters are the gated entry points, and each calls the helper only
after its own gate validator has admitted the statement.
"""

from typing import Any, List, Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements.dml import ReturningClause


class ReturningOptionsMixin:
    """Container for the RETURNING options shared by the three domains.

    Declares no master gate: the options describe clause shape, not whether a
    statement may carry the clause. The three statement domains own that
    decision.
    """

    __capability_kind__ = "container"
    __capability_group__ = "returning"

    def supports_returning_expressions(self) -> bool:
        """Whether non-column expressions (functions, arithmetic, CASE, ...) may
        appear in a RETURNING clause. Optimistic default; dialects that accept
        only column references (e.g. Oracle) override to ``False``.
        """
        return True

    def supports_returning_alias(self) -> bool:
        """Whether a clause-level alias (``RETURNING ... AS alias``) is
        supported. Optimistic default; dialects that reject it (e.g. SQL Server
        OUTPUT) override to ``False``.
        """
        return True

    def supports_returning_wildcard(self) -> bool:
        """Whether ``RETURNING *`` (wildcard) is supported. Optimistic default;
        dialects that reject it override to ``False``.
        """
        return True

    def supports_returning_single_row(self) -> bool:
        """Whether RETURNING is inherently single-row. Default ``False``
        (multi-row); Oracle / Firebird override to ``True``.
        """
        return False

    def supports_returning_old_new(self) -> bool:
        """Whether ``OLD.<col>`` / ``NEW.<col>`` references are permitted in a
        RETURNING clause. Default ``False``; PostgreSQL 17+ overrides.
        """
        return False

    def supports_returning_into(self) -> bool:
        """Whether a ``RETURNING ... INTO <target>`` / ``OUTPUT ... INTO``
        clause is supported. Default ``False``; SQL Server and Oracle override.
        """
        return False

    def _render_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Render the shared RETURNING clause shape.

        This is a helper, not a capability member: it answers no group's gate.
        The three domain formatters validate their own gate and then call it.
        """
        from ...expression.column_types.column_types import ColumnBase
        from ...expression.functions.aggregate import AggregateFunction
        from ...expression.functions.function_call import FunctionCall
        from ...expression.sources.subquery import Subquery
        from ...expression.value_types.wildcards import AllColumnsWildcard

        all_params: List[Any] = []
        expr_parts: List[str] = []
        for item in expr.expressions:
            if (
                (isinstance(item, FunctionCall) and item.is_aggregate)
                or isinstance(item, AggregateFunction)
                or isinstance(item, Subquery)
            ):
                raise UnsupportedFeatureError(
                    self.name,
                    "aggregate/subquery in RETURNING",
                    "A RETURNING clause is evaluated per row and cannot contain "
                    "aggregate functions or subqueries.",
                )
            if isinstance(item, AllColumnsWildcard):
                if not self.supports_returning_wildcard():
                    raise UnsupportedFeatureError(
                        self.name,
                        "wildcard in RETURNING",
                        "This dialect does not support '*' in a RETURNING clause; "
                        "list the columns explicitly.",
                    )
            elif isinstance(item, ColumnBase):
                if item.table and item.table.upper() in ("OLD", "NEW"):
                    if not self.supports_returning_old_new():
                        raise UnsupportedFeatureError(
                            self.name,
                            "OLD/NEW in RETURNING",
                            "This dialect does not support OLD/NEW row references "
                            "in a RETURNING clause.",
                        )
            else:
                if not self.supports_returning_expressions():
                    raise UnsupportedFeatureError(
                        self.name,
                        "expressions in RETURNING",
                        "This dialect only supports column references in a " "RETURNING clause.",
                    )

            expr_sql, expr_params = item.to_sql()
            expr_parts.append(expr_sql)
            all_params.extend(expr_params)

        returning_sql = f"RETURNING {', '.join(expr_parts)}"

        if expr.output_into:
            if not self.supports_returning_into():
                raise UnsupportedFeatureError(
                    self.name,
                    "RETURNING ... INTO",
                    "This dialect does not support a RETURNING/OUTPUT ... INTO target.",
                )
            returning_sql += f" INTO {expr.output_into}"

        if expr.alias:
            if not self.supports_returning_alias():
                raise UnsupportedFeatureError(
                    self.name,
                    "alias in RETURNING",
                    "This dialect does not support a expr-level alias on a " "RETURNING expr.",
                )
            returning_sql += f" AS {self.format_identifier(expr.alias)}"

        return returning_sql, tuple(all_params)

    def format_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Compatibility facade for the pre-split single formatter.

        The gated entry points are :meth:`ReturningInsertMixin.
        format_insert_returning_clause` and its UPDATE/DELETE counterparts. This
        method remains for callers that render one clause without naming the
        statement domain; it performs the shared rendering and no domain gate.
        """
        return self._render_returning_clause(expr)


class ReturningInsertMixin(ReturningOptionsMixin):
    """The ``returning_insert`` domain: INSERT may carry RETURNING."""

    __capability_group__ = "returning_insert"
    __capability_gate__ = True

    def supports_returning_insert(self) -> bool:
        """Whether RETURNING clause is supported for INSERT statements."""
        return False

    def validate_returning_insert_gate(self, expr: "ReturningClause") -> bool:
        """One check: INSERT may carry a RETURNING clause. Returns True or raises."""
        if not self.supports_returning_insert():
            raise UnsupportedFeatureError(
                self.name,
                "RETURNING clause in INSERT",
                "This dialect does not support RETURNING in INSERT statements.",
            )
        return True

    def format_insert_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to an INSERT.

        The insert gate is consulted first and unconditionally, so a dialect
        that refuses RETURNING on INSERT cannot render it through this entry
        point regardless of how the shared options are configured.
        """
        self.validate_returning_insert_gate(expr)
        return self._render_returning_clause(expr)


class ReturningUpdateMixin(ReturningOptionsMixin):
    """The ``returning_update`` domain: UPDATE may carry RETURNING."""

    __capability_group__ = "returning_update"
    __capability_gate__ = True

    def supports_returning_update(self) -> bool:
        """Whether RETURNING clause is supported for UPDATE statements."""
        return False

    def validate_returning_update_gate(self, expr: "ReturningClause") -> bool:
        """One check: UPDATE may carry a RETURNING clause. Returns True or raises."""
        if not self.supports_returning_update():
            raise UnsupportedFeatureError(
                self.name,
                "RETURNING clause in UPDATE",
                "This dialect does not support RETURNING in UPDATE statements.",
            )
        return True

    def format_update_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to an UPDATE."""
        self.validate_returning_update_gate(expr)
        return self._render_returning_clause(expr)


class ReturningDeleteMixin(ReturningOptionsMixin):
    """The ``returning_delete`` domain: DELETE may carry RETURNING."""

    __capability_group__ = "returning_delete"
    __capability_gate__ = True

    def supports_returning_delete(self) -> bool:
        """Whether RETURNING clause is supported for DELETE statements."""
        return False

    def validate_returning_delete_gate(self, expr: "ReturningClause") -> bool:
        """One check: DELETE may carry a RETURNING clause. Returns True or raises."""
        if not self.supports_returning_delete():
            raise UnsupportedFeatureError(
                self.name,
                "RETURNING clause in DELETE",
                "This dialect does not support RETURNING in DELETE statements.",
            )
        return True

    def format_delete_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to a DELETE."""
        self.validate_returning_delete_gate(expr)
        return self._render_returning_clause(expr)


class ReturningMixin(ReturningInsertMixin, ReturningUpdateMixin, ReturningDeleteMixin):
    """Compatibility aggregate: composes the three domains and their options.

    Declares no members of its own, so a dialect that composed the pre-split
    ``ReturningMixin`` keeps every answer it had and gains the three gated
    entry points.
    """
