# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_vocabulary.py
"""The partition request and value vocabularies are enums, not free strings.

There is no ``PartitionFallback`` anywhere: a refusal names its alternative with
``PartitionOperation`` members, so the ActiveRecord layer can decide on them.
"""

import dataclasses

import pytest

from rhosocial.activerecord.backend.suggestion import (
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    SuggestionAnswerStatus,
    SuggestionValueState,
)


def test_twenty_six_operations_are_enumerated():
    """Nineteen parent-partition operations plus seven subpartition ones."""
    assert len(PartitionOperation) == 26
    for name in (
        "BUILD", "ADD", "DROP", "TRUNCATE", "DETACH", "ATTACH", "EXCHANGE",
        "SPLIT", "MERGE", "COALESCE", "REMOVE_PARTITIONING", "MOVE", "ANALYZE",
        "CHECK", "OPTIMIZE", "REBUILD", "REPAIR", "RETENTION", "TABLE_DROP",
    ):
        assert hasattr(PartitionOperation, name)
    for name in (
        "SUB_ADD", "SUB_DROP", "SUB_SPLIT", "SUB_MERGE", "SUB_MOVE",
        "SUB_EXCHANGE", "SUB_COALESCE",
    ):
        assert hasattr(PartitionOperation, name)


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

    assert not hasattr(suggestion, "PartitionFallback")


def test_every_parent_operation_has_a_request_constructor():
    factories = {
        "build": PartitionRequest.for_build,
        "add": PartitionRequest.for_add,
        "drop": PartitionRequest.for_drop,
        "truncate": PartitionRequest.for_truncate,
        "detach": PartitionRequest.for_detach,
        "attach": PartitionRequest.for_attach,
        "exchange": PartitionRequest.for_exchange,
        "split": PartitionRequest.for_split,
        "merge": PartitionRequest.for_merge,
        "coalesce": PartitionRequest.for_coalesce,
        "remove_partitioning": PartitionRequest.for_remove_partitioning,
        "move": PartitionRequest.for_move,
        "analyze": PartitionRequest.for_analyze,
        "check": PartitionRequest.for_check,
        "optimize": PartitionRequest.for_optimize,
        "rebuild": PartitionRequest.for_rebuild,
        "repair": PartitionRequest.for_repair,
        "retention": PartitionRequest.for_retention,
        "table_drop": PartitionRequest.for_table_drop,
    }
    assert len(factories) == 19
    for name, factory in factories.items():
        request = factory(PartitionStrategy.RANGE)
        assert request.operation.value == name
        assert request.requested
        assert set(request.requested) <= set(PartitionRequest.PROPERTIES)


def test_every_sub_operation_has_a_request_constructor():
    factories = {
        "sub_add": PartitionRequest.for_sub_add,
        "sub_drop": PartitionRequest.for_sub_drop,
        "sub_split": PartitionRequest.for_sub_split,
        "sub_merge": PartitionRequest.for_sub_merge,
        "sub_move": PartitionRequest.for_sub_move,
        "sub_exchange": PartitionRequest.for_sub_exchange,
        "sub_coalesce": PartitionRequest.for_sub_coalesce,
    }
    assert len(factories) == 7
    for name, factory in factories.items():
        request = factory(PartitionStrategy.RANGE)
        assert request.operation.value == name
        assert request.requested


def test_a_request_carries_a_subpartition_declaration():
    sub = PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2)
    request = PartitionRequest.for_build(
        PartitionStrategy.RANGE, subpartition=sub
    )
    assert request.subpartition is sub


def test_an_unknown_property_word_is_rejected():
    with pytest.raises(ValueError, match="not a valid PartitionProperty"):
        PartitionRequest.for_drop(
            PartitionStrategy.RANGE,
            table="events",
            requested=("not_a_property",),
        )


def test_enum_members_remain_string_compatible():
    assert PartitionStrategy.RANGE == "RANGE"
    assert PartitionOperation.COALESCE == "coalesce"
    assert SuggestionValueState.VALUED == "valued"
    assert SuggestionAnswerStatus.REFUSED == "refused"


def test_serialized_request_has_no_ad_hoc_vocabulary_strings():
    request = PartitionRequest.for_sub_add(PartitionStrategy.RANGE, table="orders")
    payload = dataclasses.asdict(request)
    assert payload["strategy"] is PartitionStrategy.RANGE
    assert payload["operation"] is PartitionOperation.SUB_ADD
    assert all(isinstance(p, PartitionProperty) for p in payload["requested"])
    assert payload["table"] == "orders"
