# src/rhosocial/activerecord/backend/dialect/mixins/upsert.py
"""UPSERT (ON CONFLICT / ON DUPLICATE KEY) capability probes and formatting.

Each switch answers one fact about the clause form, and each has a matching
one-check validator. The validators run before any spelling is produced, so a
dialect that cannot express one part of the clause fails fast instead of
emitting a statement it cannot honour.

``supports_upsert()`` is the coarse question ("some upsert mechanism exists").
It is not a promise that the INSERT conflict clause works: MERGE, UPDATE OR
INSERT and ON DUPLICATE KEY are different statements, and the per-part switches
below say precisely which parts of the clause a dialect can express.
"""

from typing import Tuple, TYPE_CHECKING

from ...expression import bases
from ...expression.bases.bases import ToSQLProtocol
from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import OnConflictClause
    from ...expression.value_types.proposed import ProposedValue


class UpsertMixin:
    """Mixin providing UPSERT conflict handling support."""

    __capability_group__ = "upsert"
    __capability_gate__ = True

    def supports_upsert(self) -> bool:
        """Whether some upsert mechanism exists in this dialect.

        Defaults to False; dialects that support it override this. A True answer
        does not mean the dialect can format an INSERT conflict clause: Oracle
        and SQL Server answer True because they have MERGE, while
        ``supports_on_conflict_clause()`` stays False for them.
        """
        return False

    def validate_upsert_gate(self, expr: "OnConflictClause") -> bool:
        """One check: UPSERT is supported. Returns True or raises."""
        if not self.supports_upsert():
            raise UnsupportedFeatureError(self.name, "UPSERT")
        return True

    def supports_on_conflict_clause(self) -> bool:
        """Whether INSERT can carry a conflict clause form.

        Defaults to False: a mixin cannot announce that an unknown dialect has
        the clause form, and must not ship a formatter that would spell
        ``ON CONFLICT`` where the engine has no such grammar. Dialects that do
        have it (PostgreSQL, SQLite, MySQL, MariaDB) declare True themselves.
        """
        return False

    def supports_on_conflict_target(self) -> bool:
        """Whether the clause can name the uniqueness that triggers it.

        Defaults to False. MySQL/MariaDB answer False: ``ON DUPLICATE KEY``
        fires on any unique violation, so a named target cannot be honoured.
        """
        return False

    def supports_on_conflict_do_nothing(self) -> bool:
        """Whether the clause can express DO NOTHING honestly.

        Defaults to False. MySQL/MariaDB answer False: ``INSERT IGNORE`` is not
        DO NOTHING because it also downgrades unrelated errors to warnings.
        """
        return False

    def supports_on_conflict_do_update(self) -> bool:
        """Whether the clause can express DO UPDATE with the proposed value.

        Defaults to False. A dialect answers True only when it can write the
        value proposed by the INSERT back into the existing row.
        """
        return False

    def supports_on_conflict_update_where(self) -> bool:
        """Whether the DO UPDATE branch may carry a WHERE predicate.

        Defaults to False. MySQL/MariaDB answer False: ON DUPLICATE KEY UPDATE
        has no WHERE clause.
        """
        return False

    def supports_on_conflict_target_where(self) -> bool:
        """Whether the clause can carry the index predicate of a partial index.

        Defaults to False. PostgreSQL and SQLite require it to infer a partial
        unique index; a dialect without partial-index inference has no use for
        it.
        """
        return False

    def supports_on_conflict_constraint(self) -> bool:
        """Whether the clause can name a unique constraint instead of columns.

        Defaults to False. PostgreSQL spells ``ON CONFLICT ON CONSTRAINT``;
        SQLite infers by columns only.
        """
        return False

    def supports_multiple_on_conflict_clauses(self) -> bool:
        """
        Whether multiple ON CONFLICT clauses are supported.

        Default False; only SQLite (>= 3.35.0) overrides to True.
        """
        return False

    def validate_on_conflict_target(self, expr: "OnConflictClause") -> bool:
        """One check: a named conflict target is supported. Returns True or raises."""
        if expr.conflict_target and not self.supports_on_conflict_target():
            raise UnsupportedFeatureError(
                self.name,
                "conflict target in INSERT",
                "This dialect cannot name the uniqueness that triggers the conflict; "
                "it fires on any unique violation. Omit the target to accept that "
                "scope, or use a mechanism that can name it.",
            )
        return True

    def validate_on_conflict_do_nothing(self, expr: "OnConflictClause") -> bool:
        """One check: DO NOTHING is supported. Returns True or raises."""
        if expr.do_nothing and not self.supports_on_conflict_do_nothing():
            raise UnsupportedFeatureError(
                self.name,
                "ON CONFLICT DO NOTHING",
                "This dialect has no DO NOTHING clause, and INSERT IGNORE is not "
                "equivalent: it also downgrades unrelated errors to warnings.",
            )
        return True

    def validate_on_conflict_do_update(self, expr: "OnConflictClause") -> bool:
        """One check: DO UPDATE is supported. Returns True or raises."""
        if expr.update_assignments and not self.supports_on_conflict_do_update():
            raise UnsupportedFeatureError(
                self.name,
                "ON CONFLICT DO UPDATE",
                "This dialect cannot write the proposed row's values back into the "
                "existing row.",
            )
        return True

    def validate_on_conflict_update_where(self, expr: "OnConflictClause") -> bool:
        """One check: a WHERE on the DO UPDATE branch is supported."""
        if expr.update_where and not self.supports_on_conflict_update_where():
            raise UnsupportedFeatureError(
                self.name,
                "WHERE on the ON CONFLICT DO UPDATE branch",
                "This dialect has no WHERE on the update branch; fold the condition "
                "into the assigned expression, or use a mechanism that has one.",
            )
        return True

    def validate_on_conflict_target_where(self, expr: "OnConflictClause") -> bool:
        """One check: an index predicate for partial-index inference is supported."""
        if expr.conflict_target_where and not self.supports_on_conflict_target_where():
            raise UnsupportedFeatureError(
                self.name,
                "WHERE after the ON CONFLICT target",
                "This dialect cannot infer a partial unique index; a target predicate "
                "has no meaning here.",
            )
        return True

    def validate_on_conflict_constraint(self, expr: "OnConflictClause") -> bool:
        """One check: a named constraint as the conflict target is supported."""
        if expr.conflict_constraint and not self.supports_on_conflict_constraint():
            raise UnsupportedFeatureError(
                self.name,
                "ON CONFLICT ON CONSTRAINT",
                "This dialect infers the conflict target by columns only and cannot "
                "name a constraint.",
            )
        return True

    def format_proposed_value(self, expr: "ProposedValue") -> Tuple[str, tuple]:
        """Spell the value the INSERT proposes for a column.

        PostgreSQL and SQLite name the pseudo-relation ``excluded``; a dialect
        with another spelling (MySQL's ``VALUES(col)``) overrides this same
        method, so the caller never writes an engine name into its intent.
        """
        self.validate_upsert_gate(expr)
        return f"excluded.{self.format_identifier(expr.column)}", ()

    def format_on_conflict_clause(self, expr: "OnConflictClause") -> Tuple[str, tuple]:
        """Format an ON CONFLICT clause.

        Args:
            expr: OnConflictClause exposing ``conflict_target``,
                ``do_nothing``, ``update_assignments``, and ``update_where``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: if the dialect cannot express the requested
                part of the clause (gate, target, DO NOTHING, DO UPDATE, or the
                update-branch WHERE).
        """
        self.validate_upsert_gate(expr)
        self.validate_on_conflict_target(expr)
        self.validate_on_conflict_constraint(expr)
        self.validate_on_conflict_target_where(expr)
        self.validate_on_conflict_do_nothing(expr)
        self.validate_on_conflict_do_update(expr)
        self.validate_on_conflict_update_where(expr)
        all_params = []

        # Start with ON CONFLICT
        parts = ["ON CONFLICT"]

        # A named constraint and a column list are alternative targets.
        if expr.conflict_constraint:
            parts.append(f"ON CONSTRAINT {self.format_identifier(expr.conflict_constraint)}")
        elif expr.conflict_target:
            target_parts = []
            for target in expr.conflict_target:
                if isinstance(target, str):
                    # Column name as string
                    target_parts.append(self.format_identifier(target))
                elif isinstance(target, ToSQLProtocol):
                    # Column expression
                    target_sql, target_params = target.to_sql()
                    target_parts.append(target_sql)
                    all_params.extend(target_params)
                else:
                    # Other types - format as identifier
                    target_parts.append(self.format_identifier(str(target)))

            if target_parts:
                parts.append(f"({', '.join(target_parts)})")

            if expr.conflict_target_where:
                predicate_sql, predicate_params = expr.conflict_target_where.to_sql()
                parts.append(f"WHERE {predicate_sql}")
                all_params.extend(predicate_params)

        # Add DO NOTHING or DO UPDATE
        if expr.do_nothing:
            parts.append("DO NOTHING")
        elif expr.update_assignments:
            # DO UPDATE SET assignments
            update_parts = []
            for col, expr_val in expr.update_assignments.items():
                if isinstance(expr_val, bases.BaseExpression):
                    val_sql, val_params = expr_val.to_sql()
                    update_parts.append(f"{self.format_identifier(col)} = {val_sql}")
                    all_params.extend(val_params)
                else:
                    placeholder = self.get_parameter_placeholder()
                    update_parts.append(f"{self.format_identifier(col)} = {placeholder}")
                    all_params.append(expr_val)

            parts.append(f"DO UPDATE SET {', '.join(update_parts)}")

            # Add WHERE clause if specified
            if expr.update_where:
                where_sql, where_params = expr.update_where.to_sql()
                parts.append(f"WHERE {where_sql}")
                all_params.extend(where_params)
        else:
            # Default to DO NOTHING if no action specified
            parts.append("DO NOTHING")

        return " ".join(parts), tuple(all_params)
