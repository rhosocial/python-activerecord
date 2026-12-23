# tests/rhosocial/activerecord_test/feature/backend/core/test_collection_suggestion_verdict.py
"""Collection suggestions report an entry's status/state for one key.

The old third verdict (``unpublished``) is retired: a backend with no
catalogue is a structural skip in the resolution layer, and a key with a
decision point but no payload is an explicit ``satisfied/absent`` or
``refused/absent`` entry.
"""

from rhosocial.activerecord.backend.suggestion import (
    ColumnTypeEntry,
    ColumnTypeSuggestion,
    DataAdapterEntry,
    DataAdapterSuggestion,
    DataTypeEntry,
    DataTypeSuggestion,
    SpecificColumnTypeSuggestion,
    SpecificDataTypeSuggestion,
    SubstituteTypeEntry,
    SubstituteTypeSuggestion,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TypeFallback,
)


def test_a_table_reports_valued_and_absent_entries():
    suggestion = ColumnTypeSuggestion.from_table(
        {
            int: ColumnTypeEntry.valued(object),
            float: ColumnTypeEntry.absent(),
        }
    )
    assert suggestion.verdict(int) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
    )
    assert suggestion.verdict(float) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )
    assert suggestion.verdict(str) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )


def test_a_refusal_is_an_entry_not_a_publication_flag():
    suggestion = ColumnTypeSuggestion.from_table(
        {
            int: ColumnTypeEntry.refused(
                (TypeFallback.SUPPLY_DECLARATION,), "no class for int here"
            )
        }
    )
    assert suggestion.verdict(int) == (
        SuggestionAnswerStatus.REFUSED,
        SuggestionValueState.ABSENT,
    )
    assert suggestion.table[int].alternatives
    assert suggestion.table[int].reason


def test_specific_and_substitute_suggestions_share_the_verdict_vocabulary():
    specific_column = SpecificColumnTypeSuggestion.from_table(
        {int: ColumnTypeEntry.valued(object)}
    )
    assert specific_column.verdict(int)[0] is SuggestionAnswerStatus.SATISFIED
    assert specific_column.verdict(str) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )

    data_type = DataTypeSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        {int: DataTypeEntry.valued(object)},
    )
    assert data_type.verdict(int)[1] is SuggestionValueState.VALUED
    assert data_type.verdict(str)[1] is SuggestionValueState.ABSENT

    specific_data = SpecificDataTypeSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
        {},
    )
    assert specific_data.verdict(int) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )

    substitute = SubstituteTypeSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        {"json": SubstituteTypeEntry.for_concept("json", dict)},
    )
    assert substitute.verdict("json")[1] is SuggestionValueState.VALUED
    assert substitute.verdict("array")[1] is SuggestionValueState.ABSENT

    adapters = DataAdapterSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        {int: DataAdapterEntry.valued(object, int)},
    )
    assert adapters.verdict(int)[1] is SuggestionValueState.VALUED
    assert adapters.verdict(str)[1] is SuggestionValueState.ABSENT
