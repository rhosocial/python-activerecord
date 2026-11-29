# src/rhosocial/activerecord/backend/dialect/protocols/constraintsupport.py
"""ConstraintSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import (
        AlterConstraintAction,
        ColumnConstraint,
        ColumnForeignKeyConstraint,
        ReferencesClause,
        TableConstraint,
        ValidateConstraintAction,
    )


@runtime_checkable
class ConstraintSupport(Protocol):
    """
    Protocol for DDL constraint capability detection.

    Based on SQL standard constraint features. All methods represent
    capabilities defined in SQL standards (SQL-86 through SQL:2016).
    Backend-proprietary features (e.g., PostgreSQL NOT VALID, EXCLUDE)
    are defined in their own backend-specific protocols.

    SQL Standard Reference:
    - SQL-86: PRIMARY KEY, UNIQUE, NOT NULL, FOREIGN KEY
    - SQL-89: FOREIGN KEY (enhanced)
    - SQL-92: CHECK, ON DELETE/UPDATE, ADD/DROP CONSTRAINT
    - SQL:1999: MATCH (SIMPLE/PARTIAL/FULL), DEFERRABLE/INITIALLY
    - SQL:2016: ENFORCED/NOT ENFORCED
    """

    def supports_constraint_novalidate(self) -> bool:
        """Whether the engine accepts the form ``constraint_novalidate``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_exclude_constraint(self) -> bool:
        """Whether the engine accepts the form ``exclude_constraint``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_drop_column(self) -> bool:
        """Whether the engine accepts the form ``drop_column``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_foreign_key_on_delete(self) -> bool:
        """Whether the engine accepts the form ``foreign_key_on_delete``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_foreign_key_on_update(self) -> bool:
        """Whether the engine accepts the form ``foreign_key_on_update``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_column_character_set(self) -> bool:
        """Whether the engine accepts the form ``column_character_set``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_column_collation(self) -> bool:
        """Whether the engine accepts the form ``column_collation``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_column_comment(self) -> bool:
        """Whether the engine accepts the form ``column_comment``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    # Basic constraint types (SQL-86/SQL-92)

    def supports_primary_key_constraint(self) -> bool:
        """Whether PRIMARY KEY constraints are supported."""
        ...  # pragma: no cover

    def supports_unique_constraint(self) -> bool:
        """Whether UNIQUE constraints are supported."""
        ...  # pragma: no cover

    def supports_not_null_constraint(self) -> bool:
        """Whether NOT NULL constraints are supported."""
        ...  # pragma: no cover

    def supports_check_constraint(self) -> bool:
        """Whether CHECK constraints are supported and enforced."""
        ...  # pragma: no cover

    def supports_foreign_key_constraint(self) -> bool:
        """Whether FOREIGN KEY constraints are supported."""
        ...  # pragma: no cover

    # Named constraints (SQL-92)

    def supports_constraint_naming(self) -> bool:
        """Whether a constraint may carry a ``CONSTRAINT <name>`` prefix.

        The SQL-92 grammar opens both the column- and the table-constraint
        productions with ``[CONSTRAINT <constraint name>]``, so the default is
        ``True`` and a dialect overrides it only to refuse the prefix.
        """
        ...  # pragma: no cover

    # FK referential actions (SQL-92)

    def supports_fk_on_delete(self) -> bool:
        """Whether ON DELETE referential actions are supported."""
        ...  # pragma: no cover

    def supports_fk_on_update(self) -> bool:
        """Whether ON UPDATE referential actions are supported."""
        ...  # pragma: no cover

    # FK formatter methods

    def validate_fk_match(self, expr: "ReferencesClause") -> bool:
        """One check: FOREIGN KEY MATCH is supported."""
        ...  # pragma: no cover

    def validate_fk_on_delete(self, expr: "ReferencesClause") -> bool:
        """One check: FOREIGN KEY ON DELETE is supported."""
        ...  # pragma: no cover

    def validate_fk_on_update(self, expr: "ReferencesClause") -> bool:
        """One check: FOREIGN KEY ON UPDATE is supported."""
        ...  # pragma: no cover

    def validate_fk_deferral(self, expr: "ReferencesClause") -> bool:
        """One check: deferred foreign keys are supported."""
        ...  # pragma: no cover

    def format_references_clause(self, expr: "ReferencesClause") -> Tuple[str, tuple]:
        """Format a shared ``REFERENCES`` clause (column/table foreign keys).

        Args:
            expr: The references clause carrying the referenced table/columns
                and optional actions.

        Returns:
            Tuple of (SQL fragment, empty params tuple).
        """
        ...  # pragma: no cover

    def format_foreign_key_constraint(self, expr: "TableConstraint") -> Tuple[str, tuple]:
        """Format a table-level FOREIGN KEY constraint, including ON DELETE / ON UPDATE.

        Args:
            expr: The table constraint to format (may be a ForeignKeyConstraint).

        Returns:
            Tuple of (SQL string, empty params tuple).
        """
        ...  # pragma: no cover

    def validate_foreign_key_constraint(
        self, expr: "ColumnForeignKeyConstraint"
    ) -> bool:
        """One check: REFERENCES on a column is supported."""
        ...  # pragma: no cover

    def format_column_fk_constraint(self, expr: "ColumnForeignKeyConstraint") -> Tuple[str, tuple]:
        """Format a column-level FOREIGN KEY reference clause with actions.

        Args:
            expr: The column expr with FK reference and actions.

        Returns:
            Tuple of (SQL fragment, empty params tuple).
        """
        ...  # pragma: no cover

    # FK match modes (SQL:1999)

    def supports_fk_match(self) -> bool:
        """Whether MATCH {SIMPLE|PARTIAL|FULL} is supported."""
        ...  # pragma: no cover

    # Constraint deferral (SQL:1999)

    def supports_deferrable_constraint(self) -> bool:
        """Whether DEFERRABLE / INITIALLY DEFERRED/IMMEDIATE is supported."""
        ...  # pragma: no cover

    # Constraint enforcement control (SQL:2016)

    def supports_constraint_enforced(self) -> bool:
        """Whether ENFORCED / NOT ENFORCED constraint control is supported."""
        ...  # pragma: no cover

    def supports_alter_constraint_enforced(self) -> bool:
        """Whether ALTER CONSTRAINT enforcement control is supported."""
        ...

    def supports_validate_constraint(self) -> bool:
        """Whether VALIDATE CONSTRAINT is supported."""
        ...

    def validate_alter_constraint_enforced(self, expr: "AlterConstraintAction") -> bool:
        """One check: ALTER CONSTRAINT enforcement is supported."""
        ...  # pragma: no cover

    def format_alter_constraint_action(self, expr: "AlterConstraintAction") -> Tuple[str, tuple]:
        """Format an ALTER CONSTRAINT enforcement expr."""
        ...

    def validate_validate_constraint(self, expr: "ValidateConstraintAction") -> bool:
        """One check: VALIDATE CONSTRAINT is supported."""
        ...  # pragma: no cover

    def format_validate_constraint_action(self, expr: "ValidateConstraintAction") -> Tuple[str, tuple]:
        """Format a VALIDATE CONSTRAINT expr."""
        ...

    # ALTER TABLE constraint operations (SQL-92)

    def supports_add_constraint(self) -> bool:
        """Whether ALTER TABLE ADD CONSTRAINT is supported."""
        ...  # pragma: no cover

    def supports_drop_constraint(self) -> bool:
        """Whether ALTER TABLE DROP CONSTRAINT is supported."""
        ...  # pragma: no cover

    def supports_drop_constraint_by_kind(self) -> bool:
        """Whether a constraint may be dropped by its declaration's kind.

        ``True`` means the dialect renders ``DROP PRIMARY KEY`` /
        ``DROP UNIQUE (<cols>)`` / ``DROP FOREIGN KEY (<cols>)`` rather than
        ``DROP CONSTRAINT <name>``.  Defaults to ``False`` so no existing
        backend changes behaviour.

        When an action carries both a name and a declaration, the declaration
        only **confirms** the name if it carries that same name; an unequal or
        unnamed declaration is an **ambiguous address** and is refused, never
        resolved by preference (see
        ``ConstraintMixin._resolve_drop_constraint_address``).
        """
        ...  # pragma: no cover
