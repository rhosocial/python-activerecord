# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_maintenance_suggestions.py
"""Contracts for the per-operation partition suggestion family.

One operation, one protocol, one method, one value class. There is no
``PartitionFallback`` and no ``reason``: a refusal is stated by ``status`` and
``state`` and a tuple of ``PartitionOperation`` alternatives.
"""

import dataclasses

import pytest

from rhosocial.activerecord.backend.dialect import mixins as core_mixins
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionOperation,
    PartitionRequest,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionTableDropSuggestionSupport,
)
from rhosocial.activerecord.migration.manager import TableMigrationManager


def test_each_protocol_has_exactly_one_method():
    for operation in PartitionOperation:
        protocol_name = "Partition%sSuggestionSupport" % "".join(
            part.capitalize() for part in operation.value.split("_")
        )
        import rhosocial.activerecord.backend.suggestion.protocols as protocols

        protocol = getattr(protocols, protocol_name)
        methods = [name for name in vars(protocol) if not name.startswith("_")]
        assert len(methods) == 1, protocol_name
        assert methods[0].startswith("suggest_partition_")


def test_no_core_default_mixin_exists():
    assert not hasattr(core_mixins, "PartitionMaintenanceSuggestionMixin")


def test_a_value_is_frozen_and_uses_the_canonical_vocabulary():
    from rhosocial.activerecord.backend.suggestion import PartitionDetachSuggestion

    answer = PartitionDetachSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        alternatives=(PartitionOperation.EXCHANGE,),
    )
    assert dataclasses.is_dataclass(answer)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.state = SuggestionValueState.VALUED


def test_builtin_backends_offer_the_drop_lifecycle_point():
    """DROP TABLE is real on both built-ins even though partition DDL is absent."""
    for dialect in (DummyDialect(), SQLiteDialect()):
        assert isinstance(dialect, PartitionTableDropSuggestionSupport)
        request = PartitionRequest.for_table_drop(
            PartitionStrategy.RANGE,
            table=Table(dialect, "orders"),
        )
        answer = dialect.suggest_partition_table_drop(request)
        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.operations[0].to_sql()[0]


def test_helper_returns_none_for_a_structural_skip():
    request = PartitionRequest.for_detach(PartitionStrategy.RANGE)
    assert TableMigrationManager.partition_suggestion_operations(DummyDialect(), request) is None
    assert TableMigrationManager.partition_suggestion_operations(SQLiteDialect(), request) is None
