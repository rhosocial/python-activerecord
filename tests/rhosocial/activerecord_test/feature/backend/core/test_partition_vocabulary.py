# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_vocabulary.py
"""The partition DDL request/value vocabularies are enums, not free strings."""

import dataclasses
import inspect

import pytest

from rhosocial.activerecord.backend.suggestion import (
    ConstraintKind,
    PartitionFallback,
    PartitionKeyForm,
    PartitionMode,
    PartitionProperty,
    PartitionPruningFallback,
    PartitionPruningRequest,
    PartitionPruningSuggestion,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    PartitionSuggestionState,
    PruningVerdict,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionPruningSuggestionSupport,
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


# -- The pruning advice vocabulary (S15) -------------------------------------


def test_pruning_vocabularies_are_enums():
    assert PruningVerdict.NOT_USED.value == "not-used"
    assert PruningVerdict.UNKNOWN.value == "unknown"
    assert ConstraintKind.RANGE.value == "range"
    assert PartitionPruningFallback.SUPPLY_KEY_COLUMN.value == "supply_key_column"
    assert set(PruningVerdict) == {
        PruningVerdict.USED,
        PruningVerdict.NOT_USED,
        PruningVerdict.UNKNOWN,
    }


def test_pruning_enum_members_remain_string_compatible():
    assert PruningVerdict.USED == "used"
    assert PartitionPruningFallback.ENGINE_MANAGED == "engine_managed"


def test_not_used_must_name_an_alternative_or_a_reason():
    """A warning that says nothing actionable is noise."""
    with pytest.raises(ValueError, match="alternative or a reason"):
        PartitionPruningSuggestion(verdict=PruningVerdict.NOT_USED)
    actionable = PartitionPruningSuggestion(
        verdict=PruningVerdict.NOT_USED,
        alternatives=(PartitionPruningFallback.SUPPLY_RANGE,),
    )
    assert actionable.alternatives == (PartitionPruningFallback.SUPPLY_RANGE,)
    reasoned = PartitionPruningSuggestion(
        verdict=PruningVerdict.NOT_USED, reason="no key column is constrained"
    )
    assert reasoned.reason == "no key column is constrained"


def test_unknown_carries_only_engine_managed():
    """UNKNOWN is honest and silent; it never grows a to-do list."""
    with pytest.raises(ValueError, match="ENGINE_MANAGED"):
        PartitionPruningSuggestion(
            verdict=PruningVerdict.UNKNOWN,
            alternatives=(PartitionPruningFallback.SUPPLY_RANGE,),
        )
    engine_managed = PartitionPruningSuggestion(
        verdict=PruningVerdict.UNKNOWN,
        alternatives=(PartitionPruningFallback.ENGINE_MANAGED,),
    )
    assert engine_managed.verdict is PruningVerdict.UNKNOWN


def test_used_carries_no_alternatives():
    """Nothing to do when the layout already does the work."""
    with pytest.raises(ValueError, match="no alternatives"):
        PartitionPruningSuggestion(
            verdict=PruningVerdict.USED,
            alternatives=(PartitionPruningFallback.SUPPLY_EQUALITY,),
        )


def test_request_carries_declaration_facts_only():
    """No values, and the consumer-side mode is not restated."""
    request = PartitionPruningRequest(
        key_columns=("created_at",),
        strategy=PartitionStrategy.RANGE,
        subpartition=False,
        constrained=("created_at",),
        constraint_kinds={"created_at": ConstraintKind.RANGE},
        required_filter=False,
    )
    assert request.key_columns == ("created_at",)
    assert request.constraint_kinds["created_at"] is ConstraintKind.RANGE
    assert dataclasses.asdict(request)["required_filter"] is False
    assert "capability" not in {f.name for f in dataclasses.fields(request)}


def test_request_kinds_default_to_an_empty_closed_mapping():
    request = PartitionPruningRequest(key_columns=("tenant_id",))
    assert dict(request.constraint_kinds) == {}
    with pytest.raises(TypeError):
        request.constraint_kinds["tenant_id"] = ConstraintKind.EQUALITY


def test_protocol_declares_the_pruning_method():
    """Conformance tests have a name to check, with the value type."""
    assert "suggest_partition_pruning" in PartitionPruningSuggestionSupport.__dict__
    signature = inspect.signature(PartitionPruningSuggestionSupport.suggest_partition_pruning)
    assert list(signature.parameters) == ["self", "request"]
