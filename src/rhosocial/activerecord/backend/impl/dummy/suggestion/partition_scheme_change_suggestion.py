# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_scheme_change_suggestion.py
"""Dummy's partition scheme-change answer: the portable baseline, no action.

The dummy models no partitioned storage, so a change between two partition
declarations asks for nothing it can do. Its lifecycle answers use ``None`` for
"no action", and this point follows the same portable convention rather than
claiming an explicit server refusal.
"""

from dataclasses import replace

from rhosocial.activerecord.backend.suggestion import PartitionSchemeChangeSuggestion


class DummyPartitionSchemeChangeSuggestionMixin:
    """Decline partition-scheme changes by reporting no action."""

    def suggest_partition_scheme_change(
        self, point: PartitionSchemeChangeSuggestion
    ) -> PartitionSchemeChangeSuggestion:
        """Return ``point`` with ``operations=None`` (no action needed)."""
        return replace(point, operations=None)


__all__ = ["DummyPartitionSchemeChangeSuggestionMixin"]
