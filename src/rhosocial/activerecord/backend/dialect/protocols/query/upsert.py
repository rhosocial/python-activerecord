# src/rhosocial/activerecord/backend/dialect/protocols/query/upsert.py
"""UpsertSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.

``supports_upsert()`` answers the coarse question ("some upsert mechanism
exists"). The per-part switches below answer what the INSERT conflict clause
itself can express, one fact each, so a caller can tell "cannot do this here"
apart from "does it differently".
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression import OnConflictClause
    from ....expression.value_types.proposed import ProposedValue


@runtime_checkable
class UpsertSupport(Protocol):
    """Protocol for UPSERT operation support."""

    __capability_group__ = "upsert"
    __capability_gate__ = True

    def supports_upsert(self) -> bool:
        """Whether some upsert mechanism exists."""
        ...  # pragma: no cover

    def validate_upsert_gate(self, expr: "OnConflictClause") -> bool:
        """One check: UPSERT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def supports_on_conflict_clause(self) -> bool:
        """
        Whether INSERT statements can carry an ON CONFLICT (or backend
        equivalent, e.g. ON DUPLICATE KEY) clause.

        Independent of ``supports_upsert()``: a dialect may support upsert
        via another mechanism (e.g. Oracle MERGE) while rejecting the
        ON CONFLICT clause form.
        """
        ...  # pragma: no cover

    def supports_on_conflict_target(self) -> bool:
        """
        Whether the clause can name the uniqueness that triggers it.

        False when the clause fires on any unique violation (MySQL/MariaDB's
        ON DUPLICATE KEY), so a named target cannot be honoured.
        """
        ...  # pragma: no cover

    def supports_on_conflict_do_nothing(self) -> bool:
        """
        Whether the clause can express DO NOTHING without swallowing
        unrelated errors.
        """
        ...  # pragma: no cover

    def supports_on_conflict_do_update(self) -> bool:
        """
        Whether the clause can express DO UPDATE, including writing the
        proposed row's values back into the existing row.
        """
        ...  # pragma: no cover

    def supports_on_conflict_update_where(self) -> bool:
        """Whether the DO UPDATE branch may carry a WHERE predicate."""
        ...  # pragma: no cover

    def supports_on_conflict_target_where(self) -> bool:
        """
        Whether the clause can carry the index predicate of a partial unique
        index (``ON CONFLICT (cols) WHERE <predicate> DO ...``).

        PostgreSQL and SQLite require it to infer a partial index; a dialect
        without partial-index inference answers False.
        """
        ...  # pragma: no cover

    def supports_on_conflict_constraint(self) -> bool:
        """
        Whether the clause can name a unique constraint instead of a column
        list (``ON CONFLICT ON CONSTRAINT <name>``). PostgreSQL does; SQLite
        infers by columns only.
        """
        ...  # pragma: no cover

    def supports_multiple_on_conflict_clauses(self) -> bool:
        """
        Whether a single INSERT can carry more than one ON CONFLICT clause.

        Currently only SQLite (>= 3.35.0) supports this.
        """
        ...  # pragma: no cover

    def validate_on_conflict_target(self, expr: "OnConflictClause") -> bool:
        """One check: a named conflict target is supported."""
        ...  # pragma: no cover

    def validate_on_conflict_do_nothing(self, expr: "OnConflictClause") -> bool:
        """One check: DO NOTHING is supported."""
        ...  # pragma: no cover

    def validate_on_conflict_do_update(self, expr: "OnConflictClause") -> bool:
        """One check: DO UPDATE is supported."""
        ...  # pragma: no cover

    def validate_on_conflict_update_where(self, expr: "OnConflictClause") -> bool:
        """One check: a WHERE on the DO UPDATE branch is supported."""
        ...  # pragma: no cover

    def validate_on_conflict_target_where(self, expr: "OnConflictClause") -> bool:
        """One check: an index predicate for partial-index inference is supported."""
        ...  # pragma: no cover

    def validate_on_conflict_constraint(self, expr: "OnConflictClause") -> bool:
        """One check: a named constraint as the conflict target is supported."""
        ...  # pragma: no cover

    def format_proposed_value(self, expr: "ProposedValue") -> Tuple[str, tuple]:
        """Spell the value the INSERT proposes for a column."""
        ...  # pragma: no cover

    def format_on_conflict_clause(self, expr: "OnConflictClause") -> Tuple[str, tuple]:
        """
        Format ON CONFLICT clause.

        Args:
            expr: OnConflictClause object

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted clause.
        """
        ...  # pragma: no cover
