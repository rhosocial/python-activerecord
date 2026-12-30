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
    __capability_gate__ = "validate_merge_statement_gate"

    def supports_merge_statement(self) -> bool:
        """Whether MERGE statement is supported."""
        ...  # pragma: no cover

    def supports_merge_do_nothing(self) -> bool:
        """Whether a WHEN branch may end in DO NOTHING."""
        ...  # pragma: no cover

    def supports_merge_when_not_matched_by_source(self) -> bool:
        """Whether the statement has a WHEN NOT MATCHED BY SOURCE branch."""
        ...  # pragma: no cover

    def validate_merge_statement_gate(self, expr: "MergeStatement") -> bool:
        """One check: MERGE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_merge_do_nothing(self, expr: "MergeAction") -> bool:
        """One check: the dialect's MERGE can say DO NOTHING."""
        ...  # pragma: no cover

    def validate_merge_when_not_matched_by_source(
        self, expr: "MergeStatement"
    ) -> bool:
        """One check: the statement may carry a BY SOURCE branch."""
        ...  # pragma: no cover

    def validate_merge_action_branch(self, expr: "MergeAction") -> bool:
        """One check: the action is legal in the branch carried by the node."""
        ...  # pragma: no cover

    def validate_merge_action_assignments(self, expr: "MergeAction") -> bool:
        """One check: the action carries the assignments its spelling takes."""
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
