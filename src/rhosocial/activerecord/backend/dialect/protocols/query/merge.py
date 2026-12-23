# src/rhosocial/activerecord/backend/dialect/protocols/query/merge.py
"""MergeSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression import MergeAction, MergeStatement


@runtime_checkable
class MergeSupport(Protocol):
    """Protocol for MERGE statement support."""

    __capability_group__ = "merge_statement"
    __capability_gate__ = "validate_merge_statement_supported"

    def supports_merge_statement(self) -> bool:
        """Whether MERGE statement is supported."""
        ...  # pragma: no cover

    def validate_merge_statement_supported(self, expr: "MergeStatement") -> bool:
        """One check: MERGE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_merge_statement(self, expr: "MergeStatement") -> Tuple[str, tuple]:
        """
        Formats a complete MERGE statement from a MergeStatement object.

        Args:
            expr: MergeStatement object containing the merge specifications

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted statement.
        """
        ...  # pragma: no cover

    def format_merge_action(self, expr: "MergeAction") -> Tuple[str, tuple]:
        ...  # pragma: no cover
