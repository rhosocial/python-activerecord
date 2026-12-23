# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_vocabulary.py
"""The partition request and value vocabularies are typed, not free strings.

One operation, one request class: there is no generic ``PartitionRequest`` and
no ``PartitionFallback``. ``operation`` is the class's identity, not a field a
caller can rewrite.
"""

import dataclasses

import pytest

from rhosocial.activerecord.backend.suggestion import (
    PartitionAddRequest,
    PartitionAnalyzeRequest,
    PartitionAttachRequest,
    PartitionBuildRequest,
    PartitionCheckRequest,
    PartitionCoalesceRequest,
    PartitionDetachRequest,
    PartitionDropRequest,
    PartitionExchangeRequest,
    PartitionMergeRequest,
    PartitionMoveRequest,
    PartitionOperation,
    PartitionOptimizeRequest,
    PartitionProperty,
    PartitionRebuildRequest,
    PartitionRemovePartitioningRequest,
    PartitionRepairRequest,
    PartitionRequestBase,
    PartitionRetentionRequest,
    PartitionSplitRequest,
    PartitionStrategy,
    PartitionSubAddRequest,
    PartitionSubCoalesceRequest,
    PartitionSubDropRequest,
    PartitionSubExchangeRequest,
    PartitionSubMergeRequest,
    PartitionSubMoveRequest,
    PartitionSubpartition,
    PartitionSubSplitRequest,
    PartitionTableDropRequest,
    PartitionTruncateRequest,
    SuggestionAnswerStatus,
    SuggestionValueState,
)

_REQUESTS = {
    PartitionOperation.BUILD: PartitionBuildRequest,
    PartitionOperation.ADD: PartitionAddRequest,
    PartitionOperation.DROP: PartitionDropRequest,
    PartitionOperation.TRUNCATE: PartitionTruncateRequest,
    PartitionOperation.DETACH: PartitionDetachRequest,
    PartitionOperation.ATTACH: PartitionAttachRequest,
    PartitionOperation.EXCHANGE: PartitionExchangeRequest,
    PartitionOperation.SPLIT: PartitionSplitRequest,
    PartitionOperation.MERGE: PartitionMergeRequest,
    PartitionOperation.COALESCE: PartitionCoalesceRequest,
    PartitionOperation.REMOVE_PARTITIONING: PartitionRemovePartitioningRequest,
    PartitionOperation.MOVE: PartitionMoveRequest,
    PartitionOperation.ANALYZE: PartitionAnalyzeRequest,
    PartitionOperation.CHECK: PartitionCheckRequest,
    PartitionOperation.OPTIMIZE: PartitionOptimizeRequest,
    PartitionOperation.REBUILD: PartitionRebuildRequest,
    PartitionOperation.REPAIR: PartitionRepairRequest,
    PartitionOperation.RETENTION: PartitionRetentionRequest,
    PartitionOperation.TABLE_DROP: PartitionTableDropRequest,
    PartitionOperation.SUB_ADD: PartitionSubAddRequest,
    PartitionOperation.SUB_DROP: PartitionSubDropRequest,
    PartitionOperation.SUB_SPLIT: PartitionSubSplitRequest,
    PartitionOperation.SUB_MERGE: PartitionSubMergeRequest,
    PartitionOperation.SUB_MOVE: PartitionSubMoveRequest,
    PartitionOperation.SUB_EXCHANGE: PartitionSubExchangeRequest,
    PartitionOperation.SUB_COALESCE: PartitionSubCoalesceRequest,
}


def test_twenty_six_operations_are_enumerated():
    """Nineteen parent-partition operations plus seven subpartition ones."""
    assert len(PartitionOperation) == 26


def test_twenty_six_operations_have_twenty_six_request_classes():
    assert set(_REQUESTS) == set(PartitionOperation)
    assert len(set(_REQUESTS.values())) == 26
    for operation, request_class in _REQUESTS.items():
        assert request_class.OPERATION is operation, request_class.__name__
        request = request_class(PartitionStrategy.RANGE)
        assert request.operation is operation
        assert request.requested
        assert set(request.requested) <= set(PartitionRequestBase.PROPERTIES)


def test_there_is_no_generic_partition_request():
    import rhosocial.activerecord.backend.suggestion as suggestion
    import rhosocial.activerecord.backend.suggestion.definitions as definitions
    from rhosocial.activerecord.backend.suggestion.definitions import partition

    assert "PartitionRequest" not in vars(suggestion)
    assert "PartitionRequest" not in vars(definitions)
    assert "PartitionRequest" not in vars(partition)


def test_the_shared_value_and_answer_states_are_the_canonical_three_and_two():
    assert set(SuggestionValueState) == {
        SuggestionValueState.VALUED,
        SuggestionValueState.ABSORBED,
        SuggestionValueState.ABSENT,
    }
    assert set(SuggestionAnswerStatus) == {
        SuggestionAnswerStatus.SATISFIED,
        SuggestionAnswerStatus.REFUSED,
    }


def test_no_fallback_vocabulary_exists():
    """There is no ``PartitionFallback`` class or module anywhere."""
    import rhosocial.activerecord.backend.suggestion as suggestion

    assert "PartitionFallback" not in vars(suggestion)


def test_operation_is_the_class_identity_not_a_request_field():
    request = PartitionAddRequest(PartitionStrategy.RANGE)
    payload = dataclasses.asdict(request)
    assert "operation" not in payload
    assert [field.name for field in dataclasses.fields(PartitionRequestBase)] == [
        "strategy",
        "requested",
        "table",
    ]
    with pytest.raises(dataclasses.FrozenInstanceError):
        request.table = object()


def test_requested_defaults_to_the_operation_set_and_can_only_narrow():
    request = PartitionDropRequest(PartitionStrategy.RANGE)
    assert PartitionProperty.NAMES in request.requested
    narrowed = PartitionDropRequest(PartitionStrategy.RANGE, requested=(PartitionProperty.NAMES,))
    assert narrowed.requested == (PartitionProperty.NAMES,)
    with pytest.raises(ValueError, match="not a valid PartitionProperty"):
        PartitionDropRequest(PartitionStrategy.RANGE, table="events", requested=("not_a_property",))


def test_a_request_declares_only_its_operation_fields():
    assert "count" in {field.name for field in dataclasses.fields(PartitionBuildRequest)}
    assert "count" not in {field.name for field in dataclasses.fields(PartitionDropRequest)}
    with pytest.raises(TypeError):
        PartitionDropRequest(PartitionStrategy.RANGE, count=1)


def test_a_request_carries_a_subpartition_declaration():
    sub = PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2)
    request = PartitionBuildRequest(PartitionStrategy.RANGE, subpartition=sub)
    assert request.subpartition is sub
    added = PartitionAddRequest(PartitionStrategy.RANGE, subpartition=sub)
    assert added.subpartition is sub
    with pytest.raises(TypeError):
        PartitionDropRequest(PartitionStrategy.RANGE, subpartition=sub)


def test_a_strategy_word_normalises_to_the_member():
    assert PartitionDropRequest("RANGE").strategy is PartitionStrategy.RANGE


def test_table_drop_requires_an_expression_table():
    with pytest.raises(TypeError, match="Table reference"):
        PartitionTableDropRequest(PartitionStrategy.RANGE, table="orders")


def test_enum_members_remain_string_compatible():
    assert PartitionStrategy.RANGE == "RANGE"
    assert PartitionOperation.COALESCE == "coalesce"
    assert SuggestionValueState.VALUED == "valued"
    assert SuggestionAnswerStatus.REFUSED == "refused"


def test_serialized_request_has_no_ad_hoc_vocabulary_strings():
    request = PartitionSubAddRequest(PartitionStrategy.RANGE, table="orders")
    payload = dataclasses.asdict(request)
    assert payload["strategy"] is PartitionStrategy.RANGE
    assert type(request).OPERATION is PartitionOperation.SUB_ADD
    assert all(isinstance(p, PartitionProperty) for p in payload["requested"])
    assert payload["table"] == "orders"
