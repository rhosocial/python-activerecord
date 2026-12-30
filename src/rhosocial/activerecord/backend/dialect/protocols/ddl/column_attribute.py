# src/rhosocial/activerecord/backend/dialect/protocols/ddl/column_attribute.py
"""ColumnAttributeSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements.ddl_table import ColumnClause


@runtime_checkable
class ColumnAttributeSupport(Protocol):
    """Protocol for formatting explicitly supplied column attributes."""

    def format_column_attribute(self, expr: "ColumnClause") -> "Tuple[str, tuple]":
        """Format one selected attribute as a column-definition fragment.

        Args:
            expr: A selected (renderable) column attribute.

        Returns:
            A ``(sql, params)`` tuple with a leading space (DDL accepts no
            bind parameters, so ``params`` is normally empty).
        """
        ...  # pragma: no cover
