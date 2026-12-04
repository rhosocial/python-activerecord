# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_suggestion.py
"""Dummy's partition-lifecycle answers: the portable baseline, declined.

One mixin per lifecycle point, mirroring the SQLite suggestion package. Each
answer is an explicit decline -- the dummy models no partitioned storage, so it
states no action rather than inventing a chain.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    PartitionRequest,
    partition_property_reports,
)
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

    def suggest_partition_build(self, request: "PartitionRequest") -> "PartitionBuildSuggestion":
        """Decline partition-build suggestions, keeping the portable baseline plain."""
        from rhosocial.activerecord.backend.suggestion import PartitionBuildSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionBuildSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionAddSuggestionMixin:
    """Decline partition-add suggestions, keeping the portable baseline plain."""

    def suggest_partition_add(self, request: "PartitionRequest") -> "PartitionAddSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionAddSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionAddSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionDropSuggestionMixin:
    """Decline partition-drop suggestions, keeping the portable baseline plain."""

    def suggest_partition_drop(self, request: "PartitionRequest") -> "PartitionDropSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionDropSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionDropSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionTableDropSuggestionMixin:
    """Decline partition table drop suggestions (portable baseline)."""

    def suggest_partition_table_drop(
        self, request: "PartitionRequest"
    ) -> "PartitionTableDropSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionTableDropSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionTableDropSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionTableAlterSuggestionMixin:
    """Decline partition table alter suggestions (portable baseline)."""

    def suggest_partition_table_alter(
        self, request: "PartitionRequest"
    ) -> "PartitionTableAlterSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionTableAlterSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionTableAlterSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionSplitSuggestionMixin:
    """Decline partition split suggestions (portable baseline)."""

    def suggest_partition_split(self, request: "PartitionRequest") -> "PartitionSplitSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionSplitSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionSplitSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionMergeSuggestionMixin:
    """Decline partition merge suggestions (portable baseline)."""

    def suggest_partition_merge(self, request: "PartitionRequest") -> "PartitionMergeSuggestion":
        from rhosocial.activerecord.backend.suggestion import PartitionMergeSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionMergeSuggestion(None, reason=reason, property_reports=reports)


class DummyPartitionRetentionSuggestionMixin:
    """Decline partition-retention suggestions, keeping the portable baseline plain."""

    def suggest_partition_retention(
        self, request: "PartitionRequest"
    ) -> "PartitionRetentionSuggestion":
        """Decline partition-retention suggestions, keeping the portable baseline plain.

        Dummy implements the protocol but returns the "no action" state; it is
        the safe default, not a real backend answer. Concrete backends override
        with their own retention action chain.
        """
        from rhosocial.activerecord.backend.suggestion import PartitionRetentionSuggestion

        reason = "the dummy models no partitioned storage"
        reports = partition_property_reports(
            request.requested, (), {n: reason for n in request.requested}
        )
        return PartitionRetentionSuggestion(None, reason=reason, property_reports=reports)
