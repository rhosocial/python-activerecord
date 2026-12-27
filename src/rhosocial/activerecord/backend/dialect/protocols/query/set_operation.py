# src/rhosocial/activerecord/backend/dialect/protocols/query/set_operation.py
"""SetOperationSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.sources.query_sources import SetOperation, SetOperationKind
    from ....expression.statements.dql import SetOperationStatement

@runtime_checkable
class SetOperationSupport(Protocol):
    """Protocol for set operation (UNION, INTERSECT, EXCEPT) support."""

    def supports_union(self) -> bool:
        """Whether UNION operation is supported."""
        ...  # pragma: no cover

    def supports_union_all(self) -> bool:
        """Whether UNION ALL operation is supported."""
        ...  # pragma: no cover

    def supports_intersect(self) -> bool:
        """Whether INTERSECT operation is supported."""
        ...  # pragma: no cover

    def supports_except(self) -> bool:
        """Whether EXCEPT operation is supported."""
        ...  # pragma: no cover

    def supports_set_operation_order_by(self) -> bool:
        """Whether a compound query accepts a trailing ORDER BY."""
        ...  # pragma: no cover

    def supports_set_operation_limit_offset(self) -> bool:
        """Whether a compound query accepts a trailing LIMIT/OFFSET."""
        ...  # pragma: no cover

    def supports_set_operation_for_update(self) -> bool:
        """Whether a locking clause is allowed with a compound query."""
        ...  # pragma: no cover

    def supports_set_operation_parenthesized_arms(self) -> bool:
        """Whether compound arms may be parenthesised."""
        ...  # pragma: no cover

    def set_operation_keyword(self, op: "SetOperationKind") -> str:
        """The SQL keyword spelling for a compound operation."""
        ...  # pragma: no cover

    def format_set_operation(
        self, expr: "SetOperation"
    ) -> "Tuple[str, tuple]":
        """Format a SetOperation node (UNION, INTERSECT, EXCEPT)."""
        ...  # pragma: no cover

    def format_set_operation_statement(
        self, expr: "SetOperationStatement"
    ) -> "Tuple[str, tuple]":
        """Format a SetOperationStatement node (a compound SELECT)."""
        ...  # pragma: no cover
