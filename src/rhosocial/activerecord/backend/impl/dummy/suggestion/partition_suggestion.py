# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_suggestion.py
"""Dummy's partition-lifecycle answers: the portable baseline, declined.

One mixin per lifecycle point, mirroring the SQLite suggestion package. Each
answer is an explicit decline -- the dummy models no partitioned storage, so it
states no action rather than inventing a chain.
"""

from rhosocial.activerecord.backend.suggestion import (
    PartitionAddSuggestion,
    PartitionBuildSuggestion,
    PartitionDropSuggestion,
    PartitionMergeSuggestion,
    PartitionRetentionSuggestion,
    PartitionSplitSuggestion,
    PartitionTableAlterSuggestion,
    PartitionTableDropSuggestion,
)

__all__ = [
    "DummyPartitionBuildSuggestionMixin",
    "DummyPartitionAddSuggestionMixin",
    "DummyPartitionDropSuggestionMixin",
    "DummyPartitionSplitSuggestionMixin",
    "DummyPartitionMergeSuggestionMixin",
    "DummyPartitionRetentionSuggestionMixin",
    "DummyPartitionTableAlterSuggestionMixin",
    "DummyPartitionTableDropSuggestionMixin",
]


class DummyPartitionBuildSuggestionMixin:
    """Decline partition-build suggestions, keeping the portable baseline plain."""

    def suggest_partition_build(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionBuildSuggestion":
        """Decline partition-build suggestions, keeping the portable baseline plain."""
        from rhosocial.activerecord.backend.suggestion import PartitionBuildSuggestion

        return PartitionBuildSuggestion(None)


class DummyPartitionAddSuggestionMixin:
    """Decline partition-add suggestions, keeping the portable baseline plain."""

    def suggest_partition_add(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionAddSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionAddSuggestion

        return PartitionAddSuggestion(None)


class DummyPartitionDropSuggestionMixin:
    """Decline partition-drop suggestions, keeping the portable baseline plain."""

    def suggest_partition_drop(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionDropSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionDropSuggestion

        return PartitionDropSuggestion(None)


class DummyPartitionTableDropSuggestionMixin:
    """Decline partition table drop suggestions (portable baseline)."""

    def suggest_partition_table_drop(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionTableDropSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionTableDropSuggestion

        return PartitionTableDropSuggestion(None)


class DummyPartitionTableAlterSuggestionMixin:
    """Decline partition table alter suggestions (portable baseline)."""

    def suggest_partition_table_alter(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionTableAlterSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionTableAlterSuggestion

        return PartitionTableAlterSuggestion(None)


class DummyPartitionSplitSuggestionMixin:
    """Decline partition split suggestions (portable baseline)."""

    def suggest_partition_split(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionSplitSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionSplitSuggestion

        return PartitionSplitSuggestion(None)


class DummyPartitionMergeSuggestionMixin:
    """Decline partition merge suggestions (portable baseline)."""

    def suggest_partition_merge(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionMergeSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionMergeSuggestion

        return PartitionMergeSuggestion(None)


class DummyPartitionRetentionSuggestionMixin:
    """Decline partition-retention suggestions, keeping the portable baseline plain."""

    def suggest_partition_retention(
        self, strategy: "PartitionByClause", plan: object
    ) -> "PartitionRetentionSuggestion":
        """Decline partition-retention suggestions, keeping the portable baseline plain.

        Dummy implements the protocol but returns the "no action" state; it is
        the safe default, not a real backend answer. Concrete backends override
        with their own retention action chain.
        """
        from rhosocial.activerecord.backend.suggestion import PartitionRetentionSuggestion

        return PartitionRetentionSuggestion(None)