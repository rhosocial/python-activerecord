# src/rhosocial/activerecord/backend/impl/dummy/suggestion/batch_limits_suggestion.py
"""Dummy's batch limits: the contract stand-in, no storage behind it.

The dummy dialect models no storage, so it states no static dimension. That is
a legitimate ``satisfied/absent`` answer -- "no static limit" -- not a refusal,
and it lets the shared contract run without a database.
"""

from rhosocial.activerecord.backend.suggestion.definitions.batch_limits import (
    BatchLimitsRequest,
    BatchLimitsSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_BATCH_LIMITS_REQUEST = BatchLimitsRequest()

class DummyBatchLimitsSuggestionMixin:
    """Answer with no declared limit, so the caller's batch size stands."""

    def suggest_batch_limits(
        self, request: BatchLimitsRequest = _DEFAULT_BATCH_LIMITS_REQUEST
    ) -> BatchLimitsSuggestion:
        return BatchLimitsSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
            reason="the dummy dialect models no storage and declares no limit",
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [],
                {
                    property_.value: "the dummy dialect declares no static limit"
                    for property_ in request.requested
                },
            ),
        )


__all__ = ["DummyBatchLimitsSuggestionMixin"]
