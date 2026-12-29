# tests/rhosocial/activerecord_test/feature/backend/sqlite/suggestion/test_sqlite_upsert_suggestion.py
"""SQLite's upsert answer, including the version gate."""

from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    ConflictAction,
    ObjectKind,
    SuggestionAnswerStatus,
    UpsertFallback,
    UpsertMechanism,
    UpsertRequest,
    UpsertSuggestion,
    UpsertTargetMode,
)


def test_unicode_old_sqlite_refuses_with_a_version_route():
    answer = SQLiteDialect(version=(3, 20, 0)).suggest_upsert(
        UpsertRequest(action=ConflictAction.DO_NOTHING)
    )

    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives == (UpsertFallback.NEWER_VERSION,)
    assert "3.24.0" in answer.reason


def test_unicode_modern_sqlite_satisfies_with_the_named_target():
    answer = SQLiteDialect(version=(3, 50, 0)).suggest_upsert(
        UpsertRequest(
            action=ConflictAction.DO_UPDATE,
            target=("owner", "key"),
            update_columns=("a",),
        )
    )

    assert isinstance(answer, UpsertSuggestion)
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.mechanism is UpsertMechanism.CONFLICT_CLAUSE
    assert answer.target_mode is UpsertTargetMode.EXPLICIT


def test_an_omitted_target_is_implicit():
    answer = SQLiteDialect(version=(3, 50, 0)).suggest_upsert(
        UpsertRequest(action=ConflictAction.DO_UPDATE, update_columns=("a",))
    )

    assert answer.target_mode is UpsertTargetMode.IMPLICIT


def test_a_view_is_refused():
    answer = SQLiteDialect(version=(3, 50, 0)).suggest_upsert(
        UpsertRequest(action=ConflictAction.DO_NOTHING, object_kind=ObjectKind.VIEW)
    )

    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives == (UpsertFallback.WRITABLE_OBJECT,)
