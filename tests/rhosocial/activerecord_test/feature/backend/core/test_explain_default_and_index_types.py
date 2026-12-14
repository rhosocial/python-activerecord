# tests/rhosocial/activerecord_test/feature/backend/core/test_explain_default_and_index_types.py
"""EXPLAIN default resolution and the index-type collection."""

import pytest

from rhosocial.activerecord.backend.expression.statements import (
    ExplainFormat,
    ExplainOptions,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import (
    ExplainFormatSuggestion,
    ExplainPlanMode,
    IndexTypeSuggestion,
    IndexTypeVerdict,
    SuggestionAnswerStatus,
    SuggestionValueState,
)


class TestIndexTypeSuggestion:
    def test_membership_is_case_insensitive(self):
        suggestion = IndexTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            types=("BTREE", "HASH"),
        )
        assert suggestion.verdict("btree") is IndexTypeVerdict.LISTED
        assert suggestion.verdict("HASH") is IndexTypeVerdict.LISTED
        assert suggestion.verdict("GIN") is IndexTypeVerdict.UNLISTED

    def test_an_empty_catalogue_lists_nothing(self):
        suggestion = IndexTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            types=(),
            reason="this dialect publishes no index types",
        )
        assert suggestion.verdict("BTREE") is IndexTypeVerdict.ABSENT

    def test_the_dummy_declares_btree(self):
        suggestion = DummyDialect().suggest_index_types()
        assert suggestion.types == ("BTREE",)
        assert suggestion.verdict("BTREE") is IndexTypeVerdict.LISTED


class TestExplainDefault:
    def test_the_dummy_default_is_json(self):
        options = ExplainOptions.resolve(DummyDialect())
        assert options.format is ExplainFormat.JSON

    def test_an_explicit_format_wins(self):
        options = ExplainOptions.resolve(DummyDialect(), format=ExplainFormat.TEXT)
        assert options.format is ExplainFormat.TEXT

    def test_an_explicit_format_name_wins(self):
        options = ExplainOptions.resolve(DummyDialect(), format_name="TEXT")
        assert options.format is None
        assert options.format_name == "TEXT"

    def test_a_dialect_without_the_suggestion_keeps_no_format(self):
        options = ExplainOptions.resolve(object())
        assert options.format is None

    def test_a_recommended_but_unavailable_format_is_ignored(self, monkeypatch):
        dialect = DummyDialect()
        monkeypatch.setattr(dialect, "supports_explain_format_json", lambda: False)
        options = ExplainOptions.resolve(dialect)
        assert options.format is None

    def test_a_refused_suggestion_keeps_no_format(self, monkeypatch):
        dialect = DummyDialect()
        monkeypatch.setattr(
            dialect,
            "suggest_explain_format",
            lambda request: ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(ExplainFormat.TEXT,),
                reason="JSON is not available",
            ),
        )
        options = ExplainOptions.resolve(dialect)
        assert options.format is None

    def test_a_malformed_recommendation_is_rejected(self, monkeypatch):
        dialect = DummyDialect()
        monkeypatch.setattr(dialect, "suggest_explain_format", lambda request: object())
        with pytest.raises(TypeError):
            ExplainOptions.resolve(dialect)

    def test_the_request_carries_the_caller_facts(self, monkeypatch):
        dialect = DummyDialect()
        seen = []

        def suggest(request):
            seen.append(request)
            return ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.ABSENT,
            )

        monkeypatch.setattr(dialect, "suggest_explain_format", suggest)
        ExplainOptions.resolve(dialect, analyze=True)
        assert seen[-1].analyze is True
        assert seen[-1].plan_mode is ExplainPlanMode.ACTUAL

    @pytest.mark.parametrize("fmt", list(ExplainFormat))
    def test_a_suggested_format_is_used_when_its_switch_is_true(self, monkeypatch, fmt):
        dialect = DummyDialect()
        monkeypatch.setattr(
            dialect,
            "suggest_explain_format",
            lambda request: ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                format=fmt,
            ),
        )
        options = ExplainOptions.resolve(dialect)
        assert options.format is fmt

    @pytest.mark.parametrize("fmt", list(ExplainFormat))
    def test_a_suggested_format_is_never_used_when_its_switch_is_false(self, monkeypatch, fmt):
        dialect = DummyDialect()
        monkeypatch.setattr(
            dialect,
            "suggest_explain_format",
            lambda request: ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                format=fmt,
            ),
        )
        monkeypatch.setattr(dialect, f"supports_explain_format_{fmt.value.lower()}", lambda: False)
        options = ExplainOptions.resolve(dialect)
        assert options.format is None
