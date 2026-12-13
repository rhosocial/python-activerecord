# tests/rhosocial/activerecord_test/feature/backend/core/test_explain_default_and_index_types.py
"""EXPLAIN default resolution and the index-type collection."""

import pytest

from rhosocial.activerecord.backend.expression.statements import (
    ExplainFormat,
    ExplainOptions,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import IndexTypeSuggestion


class TestIndexTypeSuggestion:
    def test_membership_is_case_insensitive(self):
        suggestion = IndexTypeSuggestion(types=("BTREE", "HASH"))
        assert suggestion.verdict("btree") == "listed"
        assert suggestion.verdict("HASH") == "listed"
        assert suggestion.verdict("GIN") == "unlisted"

    def test_an_unpublished_set_lists_nothing(self):
        suggestion = IndexTypeSuggestion(types=("BTREE",), published=False)
        assert suggestion.verdict("BTREE") == "unpublished"

    def test_the_dummy_declares_btree(self):
        suggestion = DummyDialect().suggest_index_types()
        assert suggestion.types == ("BTREE",)
        assert suggestion.verdict("BTREE") == "listed"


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

    def test_a_malformed_recommendation_is_ignored(self, monkeypatch):
        dialect = DummyDialect()
        monkeypatch.setattr(
            dialect,
            "suggest_explain_format",
            lambda: type("S", (), {"format": "NOT-A-FORMAT"})(),
        )
        options = ExplainOptions.resolve(dialect)
        assert options.format is None
