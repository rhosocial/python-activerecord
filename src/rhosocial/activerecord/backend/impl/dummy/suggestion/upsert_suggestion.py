# src/rhosocial/activerecord/backend/impl/dummy/suggestion/upsert_suggestion.py
"""The dummy dialect's upsert answer.

The dummy dialect is core's runnable reference: it declares every part of the
ON CONFLICT clause, so the reference answer is the full clause form. A table
gets a satisfied answer, with an explicit target when the caller named one and
an implicit one otherwise; a view is refused because it is not assumed
writable.
"""

from ....suggestion import (
    ObjectKind,
    SuggestionAnswerStatus,
    UpsertFallback,
    UpsertMechanism,
    UpsertRequest,
    UpsertSuggestion,
    UpsertTargetMode,
)

_NOT_WRITABLE = UpsertSuggestion(
    status=SuggestionAnswerStatus.REFUSED,
    alternatives=(UpsertFallback.WRITABLE_OBJECT,),
    reason="a view is not assumed writable",
)


class DummyUpsertSuggestionMixin:
    """Suggest the same full clause answer the dummy dialect advertises."""

    def suggest_upsert(self, request: UpsertRequest) -> UpsertSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return _NOT_WRITABLE
        target_mode = (
            UpsertTargetMode.EXPLICIT
            if request.target or request.constraint
            else UpsertTargetMode.IMPLICIT
        )
        return UpsertSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            mechanism=UpsertMechanism.CONFLICT_CLAUSE,
            target_mode=target_mode,
        )


__all__ = ["DummyUpsertSuggestionMixin"]
