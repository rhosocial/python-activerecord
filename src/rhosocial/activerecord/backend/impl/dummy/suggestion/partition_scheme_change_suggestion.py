# src/rhosocial/activerecord/backend/impl/dummy/suggestion/partition_scheme_change_suggestion.py
"""Dummy's partition scheme-change answer: the portable baseline, no action.

The dummy models no partitioned storage, so a change between two partition
declarations asks for nothing it can do. It answers ``satisfied/absent`` with a
reason rather than claiming a server refusal.
"""

from rhosocial.activerecord.backend.suggestion.definitions.change_plan import (
    PartitionSchemeChangeRequest,
    PartitionSchemeChangeSuggestion,
    change_point_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST = PartitionSchemeChangeRequest()

class DummyPartitionSchemeChangeSuggestionMixin:
    """Decline partition-scheme changes by reporting no action."""

    def suggest_partition_scheme_change(
        self, request: PartitionSchemeChangeRequest = _DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST
    ) -> PartitionSchemeChangeSuggestion:
        """Answer with no action: the dummy has no partitioned storage."""
        return PartitionSchemeChangeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            reason="the dummy dialect models no partitioned storage",
            property_reports=change_point_reports(
                request.requested, request.requested
            ),
        )


__all__ = ["DummyPartitionSchemeChangeSuggestionMixin"]
