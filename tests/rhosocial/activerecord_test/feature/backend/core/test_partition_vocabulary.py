# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_vocabulary.py
"""The partition DDL request/value vocabularies are enums, not free strings."""

import dataclasses

from rhosocial.activerecord.backend.suggestion import (
    PartitionFallback,
    PartitionKeyForm,
    PartitionMode,
    PartitionProperty,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    PartitionSuggestionState,
)


def test_closed_vocabularies_are_enums():
    assert PartitionStrategy.RANGE_COLUMNS.value == "RANGE COLUMNS"
    assert PartitionKeyForm.TUPLE.value == "tuple"
    assert PartitionMode.REMOVE.value == "remove"
    assert PartitionProperty.SUBPARTITION.value == "subpartition"
    assert PartitionFallback.TABLE_OPTION.value == "table_option"
    assert set(PartitionSuggestionState) == {
        PartitionSuggestionState.ACTIONS,
        PartitionSuggestionState.UNSUPPORTED,
        PartitionSuggestionState.NO_ACTION,
    }


def test_intent_constructors_use_enum_properties():
    request = PartitionRequest.for_build(PartitionStrategy.RANGE)
    assert request.requested == (
        PartitionProperty.STRATEGY,
        PartitionProperty.KEYS,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.COUNT,
    )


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
    assert request.requested == (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS)


def test_enum_members_remain_string_compatible():
    assert PartitionStrategy.RANGE == "RANGE"
    assert PartitionMode.COALESCE == "coalesce"
    assert PartitionSuggestionState.ACTIONS == "actions"


def test_serialized_request_has_no_ad_hoc_vocabulary_strings():
    request = PartitionRequest.for_add(PartitionStrategy.RANGE, table="orders")
    payload = dataclasses.asdict(request)
    assert payload["strategy"] is PartitionStrategy.RANGE
    assert all(isinstance(p, PartitionProperty) for p in payload["requested"])
    assert payload["table"] == "orders"  # identifier strings are allowed
