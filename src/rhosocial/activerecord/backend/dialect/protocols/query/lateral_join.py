# src/rhosocial/activerecord/backend/dialect/protocols/lateraljoinsupport.py
"""LateralJoinSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

from ....expression import bases

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.sources.query_sources import LateralExpression

@runtime_checkable
class LateralJoinSupport(Protocol):
    """Protocol for LATERAL join support."""

    def supports_lateral_join(self) -> bool:
        """Whether LATERAL joins are supported."""
        ...  # pragma: no cover

    def format_lateral_expression(
        self, expr: "LateralExpression"
    ) -> "Tuple[str, tuple]":
        """Format a LateralExpression node."""
        ...  # pragma: no cover

    def validate_table_function_columns_aligned(
        self, expr: "bases.BaseExpression"
    ) -> bool:
        """One check: declared column types align with column names. Returns True or raises."""
        ...  # pragma: no cover

    def format_table_function_expression(
        self, expr: "bases.BaseExpression"
    ) -> "Tuple[str, tuple]":
        """Format table-valued function expression."""
        ...  # pragma: no cover
