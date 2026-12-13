# tests/rhosocial/activerecord_test/feature/backend/core/test_collection_suggestion_verdict.py
"""Collection suggestions distinguish listed, unlisted and unpublished."""

from rhosocial.activerecord.backend.suggestion import (
    ColumnTypeSuggestion,
    DataAdapterSuggestion,
    DataTypeSuggestion,
    SpecificColumnTypeSuggestion,
    SpecificDataTypeSuggestion,
    SubstituteTypeSuggestion,
)


def test_a_published_table_lists_members_and_reports_absent_ones():
    suggestion = ColumnTypeSuggestion({int: object, float: None})
    assert suggestion.verdict(int) == "listed"
    assert suggestion.verdict(float) == "unlisted"
    assert suggestion.verdict(str) == "unlisted"


def test_an_unpublished_table_is_a_third_verdict():
    suggestion = ColumnTypeSuggestion({}, published=False)
    assert suggestion.verdict(int) == "unpublished"


def test_specific_and_substitute_suggestions_share_the_verdict_vocabulary():
    specific_column = SpecificColumnTypeSuggestion({int: object})
    assert specific_column.verdict(int) == "listed"
    assert specific_column.verdict(str) == "unlisted"

    data_type = DataTypeSuggestion({int: object})
    assert data_type.verdict(int) == "listed"
    assert data_type.verdict(str) == "unlisted"

    specific_data = SpecificDataTypeSuggestion({int: object}, published=False)
    assert specific_data.verdict(int) == "unpublished"

    substitute = SubstituteTypeSuggestion({"json": dict})
    assert substitute.verdict("json") == "listed"
    assert substitute.verdict("array") == "unlisted"

    adapters = DataAdapterSuggestion({int: (object, int)})
    assert adapters.verdict(int) == "listed"
    assert adapters.verdict(str) == "unlisted"
