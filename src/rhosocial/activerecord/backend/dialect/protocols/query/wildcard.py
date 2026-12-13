# src/rhosocial/activerecord/backend/dialect/protocols/query/wildcard.py
"""WildcardSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.value_types.wildcards import AllColumnsWildcard, RowCountWildcard

@runtime_checkable
class WildcardSupport(Protocol):
    """Protocol for wildcard support in its two grammar positions.

    The asterisk is one lexical token in two contracts (spec 4.10): the
    select-list/RETURNING expansion and the aggregate row count. Each names
    its own formatter; a dialect spells one differently by overriding that
    one entry alone.
    """

    def format_all_columns_wildcard(self, expr: "AllColumnsWildcard") -> "Tuple[str, tuple]":
        """Format an AllColumnsWildcard node (* or rel.*)."""
        ...  # pragma: no cover

    def format_row_count_wildcard(self, expr: "RowCountWildcard") -> "Tuple[str, tuple]":
        """Format a RowCountWildcard node (the bare * of COUNT(*))."""
        ...  # pragma: no cover
