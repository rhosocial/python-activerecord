# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_vocabulary.py
"""The partition-maintenance request/value vocabularies are enums, not strings."""

import dataclasses

import pytest

from rhosocial.activerecord.backend.suggestion import (
    PartitionFallback,
    PartitionKeyForm,
    PartitionMoveTarget,
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    SuggestionAnswerStatus,
    SuggestionValueState,
)


def test_closed_vocabularies_are_enums():
    assert PartitionStrategy.RANGE_COLUMNS.value == "RANGE COLUMNS"
    assert PartitionKeyForm.TUPLE.value == "tuple"
    assert PartitionOperation.REMOVE_PARTITIONING.value == "remove_partitioning"
    assert PartitionMoveTarget.TABLESPACE.value == "tablespace"
    assert PartitionProperty.SUBPARTITION.value == "subpartition"
    assert PartitionFallback.TABLE_OPTION.value == "table_option"
    assert set(SuggestionValueState) == {
        SuggestionValueState.VALUED,
        SuggestionValueState.ABSORBED,
        SuggestionValueState.ABSENT,
    }
    assert set(SuggestionAnswerStatus) == {
        SuggestionAnswerStatus.SATISFIED,
        SuggestionAnswerStatus.REFUSED,
    }


def test_intent_constructors_set_the_operation_and_default_reports():
    request = PartitionRequest.for_build(PartitionStrategy.RANGE)
    assert request.operation is PartitionOperation.BUILD
    assert request.requested == (
        PartitionProperty.STRATEGY,
        PartitionProperty.KEYS,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.COUNT,
    )

    add = PartitionRequest.for_add(PartitionStrategy.RANGE)
    assert add.operation is PartitionOperation.ADD
    assert add.requested == (
        PartitionProperty.TABLE,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.SOURCE,
        PartitionProperty.SUBPARTITION,
    )


def test_every_operation_has_a_constructor_and_default_report_set():
    builders = {
        PartitionOperation.BUILD: PartitionRequest.for_build,
        PartitionOperation.ADD: PartitionRequest.for_add,
        PartitionOperation.DROP: PartitionRequest.for_drop,
        PartitionOperation.TRUNCATE: PartitionRequest.for_truncate,
        PartitionOperation.DETACH: PartitionRequest.for_detach,
        PartitionOperation.ATTACH: PartitionRequest.for_attach,
        PartitionOperation.EXCHANGE: PartitionRequest.for_exchange,
        PartitionOperation.SPLIT: PartitionRequest.for_split,
        PartitionOperation.MERGE: PartitionRequest.for_merge,
        PartitionOperation.COALESCE: PartitionRequest.for_coalesce,
        PartitionOperation.REMOVE_PARTITIONING: PartitionRequest.for_remove_partitioning,
        PartitionOperation.MOVE: PartitionRequest.for_move,
        PartitionOperation.ANALYZE: PartitionRequest.for_analyze,
        PartitionOperation.CHECK: PartitionRequest.for_check,
        PartitionOperation.OPTIMIZE: PartitionRequest.for_optimize,
        PartitionOperation.REBUILD: PartitionRequest.for_rebuild,
        PartitionOperation.REPAIR: PartitionRequest.for_repair,
        PartitionOperation.RETENTION: PartitionRequest.for_retention,
        PartitionOperation.TABLE_DROP: PartitionRequest.for_table_drop,
    }
    assert set(builders) == set(PartitionOperation)
    for operation, factory in builders.items():
        request = factory(PartitionStrategy.RANGE)
        assert request.operation is operation
        assert request.requested
        assert set(request.requested) <= set(PartitionRequest.PROPERTIES)


def test_build_request_carries_subpartition_interval_and_cluster_keys():
    sub = PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2)
    request = PartitionRequest.for_build(
        PartitionStrategy.RANGE,
        subpartition=sub,
        interval="NUMTOYMINTERVAL(1, 'MONTH')",
        cluster_keys=("tenant_id",),
        source="fk_orders_tenant",
    )
    assert request.subpartition is sub
    assert request.interval == "NUMTOYMINTERVAL(1, 'MONTH')"
    assert request.cluster_keys == ("tenant_id",)
    assert request.source == "fk_orders_tenant"


def test_add_request_carries_a_subpartition_without_changing_the_reports():
    sub = PartitionSubpartition(strategy=PartitionStrategy.HASH, count=4)
    request = PartitionRequest.for_add(PartitionStrategy.RANGE, table="events", subpartition=sub)

    assert request.subpartition is sub
    assert request.requested == (
        PartitionProperty.TABLE,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.SOURCE,
        PartitionProperty.SUBPARTITION,
    )


def test_move_request_uses_a_closed_destination_kind():
    request = PartitionRequest.for_move(
        PartitionStrategy.RANGE,
        table="events",
        names=("p0",),
        destination="fast_ts",
        destination_kind="tablespace",
    )
    assert request.destination_kind is PartitionMoveTarget.TABLESPACE


def test_unknown_requested_property_word_is_rejected():
    with pytest.raises(ValueError, match="not a valid PartitionProperty"):
        PartitionRequest.for_drop(
            PartitionStrategy.RANGE,
            table="events",
            requested=("not_a_property",),
        )


def test_properties_is_the_complete_legal_vocabulary():
    assert PartitionProperty.TABLE in PartitionRequest.PROPERTIES
    assert PartitionProperty.DESTINATION in PartitionRequest.PROPERTIES
    assert PartitionProperty.CONCURRENTLY in PartitionRequest.PROPERTIES
    assert PartitionProperty.STRATEGY in PartitionRequest.PROPERTIES


def test_enum_members_remain_string_compatible():
    assert PartitionStrategy.RANGE == "RANGE"
    assert PartitionOperation.COALESCE == "coalesce"
    assert SuggestionValueState.VALUED == "valued"
    assert SuggestionAnswerStatus.REFUSED == "refused"


def test_serialized_request_has_no_ad_hoc_vocabulary_strings():
    request = PartitionRequest.for_add(PartitionStrategy.RANGE, table="orders")
    payload = dataclasses.asdict(request)
    assert payload["strategy"] is PartitionStrategy.RANGE
    assert payload["operation"] is PartitionOperation.ADD
    assert all(isinstance(p, PartitionProperty) for p in payload["requested"])
    assert payload["table"] == "orders"  # identifier strings are allowed
