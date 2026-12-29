# tests/rhosocial/activerecord_test/feature/backend/dummy/suggestion/test_dummy_upsert_suggestion.py
"""The reference dialect's upsert answer."""

from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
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
from rhosocial.activerecord.backend.suggestion.protocols import (
    UpsertSuggestionSupport,
)


def test_the_reference_dialect_implements_the_protocol():
    assert isinstance(DummyDialect(), UpsertSuggestionSupport)


def test_a_table_gets_the_clause_form_with_an_implicit_target():
    answer = DummyDialect().suggest_upsert(UpsertRequest(action=ConflictAction.DO_NOTHING))

    assert isinstance(answer, UpsertSuggestion)
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.mechanism is UpsertMechanism.CONFLICT_CLAUSE
    assert answer.target_mode is UpsertTargetMode.IMPLICIT


def test_a_named_target_is_honoured():
    answer = DummyDialect().suggest_upsert(
        UpsertRequest(
            action=ConflictAction.DO_UPDATE, target=("owner", "key"), update_columns=("a",)
        )
    )

    assert answer.target_mode is UpsertTargetMode.EXPLICIT
    assert answer.mechanism is UpsertMechanism.CONFLICT_CLAUSE


def test_a_view_is_refused():
    answer = DummyDialect().suggest_upsert(
        UpsertRequest(action=ConflictAction.DO_NOTHING, object_kind=ObjectKind.VIEW)
    )

    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives == (UpsertFallback.WRITABLE_OBJECT,)
    assert answer.reason
