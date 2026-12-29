# tests/rhosocial/activerecord_test/feature/backend/core/test_upsert_suggestion_api.py
"""The shared upsert request/answer, exercised without a database.

The contract itself is a cross-backend one; this file fixes the shape at the
core side: the enums are the controlled vocabulary, the request and answer are
frozen values, and a dialect without the decision point is a structural skip.
"""

from __future__ import annotations

import dataclasses

import pytest

from rhosocial.activerecord.backend.suggestion import (
    ConflictAction,
    ObjectKind,
    SuggestionAnswerStatus,
    UpsertFallback,
    UpsertMechanism,
    UpsertRequest,
    UpsertSuggestion,
    UpsertTargetMode,
    resolve_upsert,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    UpsertSuggestionSupport,
)


class _ProbeDialect:
    def suggest_upsert(self, request: UpsertRequest) -> UpsertSuggestion:
        return UpsertSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            mechanism=UpsertMechanism.CONFLICT_CLAUSE,
            target_mode=UpsertTargetMode.EXPLICIT,
        )


class _WrongAnswerDialect:
    def suggest_upsert(self, request: UpsertRequest):
        return {"status": "satisfied"}


def test_the_request_and_answer_are_frozen():
    request = UpsertRequest(action=ConflictAction.DO_NOTHING)
    answer = _ProbeDialect().suggest_upsert(request)

    assert dataclasses.is_dataclass(request)
    assert dataclasses.is_dataclass(answer)
    with pytest.raises(dataclasses.FrozenInstanceError):
        request.guarded_update = True


def test_the_controlled_vocabulary_is_complete():
    assert set(ConflictAction) == {ConflictAction.DO_NOTHING, ConflictAction.DO_UPDATE}
    assert set(UpsertMechanism) == {
        UpsertMechanism.CONFLICT_CLAUSE,
        UpsertMechanism.DUPLICATE_KEY_CLAUSE,
    }
    assert set(UpsertTargetMode) == {
        UpsertTargetMode.EXPLICIT,
        UpsertTargetMode.IMPLICIT,
    }
    assert set(UpsertFallback) == {
        UpsertFallback.OTHER_STATEMENT,
        UpsertFallback.NEWER_VERSION,
        UpsertFallback.SELECT_THEN_WRITE,
        UpsertFallback.WRITABLE_OBJECT,
    }


def test_the_request_defaults_to_nothing_guarded_on_a_table():
    request = UpsertRequest(action=ConflictAction.DO_NOTHING)

    assert request.target == ()
    assert request.guarded_update is False
    assert request.object_kind is ObjectKind.TABLE
    assert request.bulk is False


def test_the_request_normalizes_field_lists_and_rejects_a_bare_string():
    request = UpsertRequest(
        action=ConflictAction.DO_UPDATE, target=["a", "b"], update_columns=["c"]
    )

    assert request.target == ("a", "b")
    with pytest.raises(TypeError):
        UpsertRequest(action=ConflictAction.DO_UPDATE, update_columns="c")
    with pytest.raises(ValueError):
        UpsertRequest(action=ConflictAction.DO_UPDATE, update_columns=["c", "c"])


def test_a_request_cannot_contradict_itself():
    with pytest.raises(ValueError):
        UpsertRequest(action=ConflictAction.DO_NOTHING, update_columns=["c"])
    with pytest.raises(ValueError):
        UpsertRequest(action=ConflictAction.DO_NOTHING, guarded_update=True)
    with pytest.raises(ValueError):
        UpsertRequest(action=ConflictAction.DO_UPDATE)


def test_a_request_names_either_a_column_target_or_a_constraint():
    with pytest.raises(ValueError):
        UpsertRequest(
            action=ConflictAction.DO_UPDATE,
            target=("a",),
            constraint="ux_a",
            update_columns=("b",),
        )
    with pytest.raises(TypeError):
        UpsertRequest(action=ConflictAction.DO_NOTHING, constraint="")

    with pytest.raises(ValueError):
        UpsertRequest(action=ConflictAction.DO_NOTHING, target_guarded=True)

    request = UpsertRequest(
        action=ConflictAction.DO_UPDATE, constraint="ux_a", update_columns=("b",)
    )
    assert request.constraint == "ux_a"
    assert request.target == ()


def test_a_satisfied_answer_names_a_mechanism_and_an_implicit_duplicate_key():
    answer = UpsertSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        mechanism=UpsertMechanism.DUPLICATE_KEY_CLAUSE,
        target_mode=UpsertTargetMode.IMPLICIT,
    )
    assert answer.target_mode is UpsertTargetMode.IMPLICIT

    with pytest.raises(ValueError):
        UpsertSuggestion(status=SuggestionAnswerStatus.SATISFIED)
    with pytest.raises(ValueError):
        UpsertSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            mechanism=UpsertMechanism.CONFLICT_CLAUSE,
        )
    with pytest.raises(ValueError):
        UpsertSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            mechanism=UpsertMechanism.DUPLICATE_KEY_CLAUSE,
            target_mode=UpsertTargetMode.EXPLICIT,
        )


def test_a_refusal_carries_a_reason_and_no_mechanism():
    answer = UpsertSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        alternatives=(UpsertFallback.OTHER_STATEMENT,),
        reason="upsert here is MERGE",
    )
    assert answer.reason == "upsert here is MERGE"

    with pytest.raises(ValueError):
        UpsertSuggestion(status=SuggestionAnswerStatus.REFUSED)
    with pytest.raises(ValueError):
        UpsertSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            mechanism=UpsertMechanism.CONFLICT_CLAUSE,
            reason="x",
        )


def test_a_dialect_implementing_the_method_satisfies_the_protocol():
    assert isinstance(_ProbeDialect(), UpsertSuggestionSupport)


def test_a_dialect_without_the_decision_point_is_a_structural_skip():
    resolution = resolve_upsert(object(), UpsertRequest(action=ConflictAction.DO_NOTHING))

    assert resolution.implemented is False
    assert resolution.answer is None


def test_a_dialect_must_answer_with_the_shared_value():
    with pytest.raises(TypeError):
        resolve_upsert(_WrongAnswerDialect(), UpsertRequest(action=ConflictAction.DO_NOTHING))
