# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/upsert_suggestion.py
"""SQLite's upsert answer.

SQLite gained the ON CONFLICT clause in 3.24.0. It can name the conflicting
uniqueness, do nothing, and update the proposed value, with a WHERE on the
update branch; the target may be omitted. Before 3.24.0 there is no upsert at
all, so the honest answer is a refusal pointing at a newer version.

The version gate is the dialect's own ``supports_upsert``; the request never
carries a version.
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


class SQLiteUpsertSuggestionMixin:
    """Suggest SQLite's ON CONFLICT plan for the configured version."""

    def suggest_upsert(self, request: UpsertRequest) -> UpsertSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return _NOT_WRITABLE
        if request.constraint is not None:
            return UpsertSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                alternatives=(UpsertFallback.OTHER_STATEMENT,),
                reason="SQLite infers the conflict target by columns only; a named "
                "constraint has no ON CONFLICT spelling",
            )
        if not self.supports_upsert():
            return UpsertSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                alternatives=(UpsertFallback.NEWER_VERSION,),
                reason="SQLite gained the ON CONFLICT clause in 3.24.0",
            )
        target_mode = UpsertTargetMode.EXPLICIT if request.target else UpsertTargetMode.IMPLICIT
        return UpsertSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            mechanism=UpsertMechanism.CONFLICT_CLAUSE,
            target_mode=target_mode,
        )


__all__ = ["SQLiteUpsertSuggestionMixin"]
