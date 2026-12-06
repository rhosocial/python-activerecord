# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_maintenance_suggestions.py
"""Contracts for the single partition-maintenance suggestion family.

- one runtime-checkable protocol with one ``suggest_partition_maintenance``
  method; the operation is a request field, not a new protocol;
- one frozen answer value with the canonical value/answer vocabulary;
- no core default mixin (a backend either implements or is structurally "no");
- dummy and SQLite implement the protocol and refuse every operation with a
  named fallback and a reason;
- the consumption helper gates on the protocol and on ``valued``.
"""

import dataclasses

import pytest

from support.partition_requests import request_for

from rhosocial.activerecord.backend.dialect import mixins as core_mixins
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionMaintenanceSuggestion,
    PartitionOperation,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionMaintenanceSuggestionSupport,
)
from rhosocial.activerecord.base.derivation import partition_suggestion_operations


def test_protocol_is_runtime_checkable_and_minimal():
    methods = [
        name
        for name in vars(PartitionMaintenanceSuggestionSupport)
        if not name.startswith("_")
    ]
    assert methods == ["suggest_partition_maintenance"]
    assert isinstance(DummyDialect(), PartitionMaintenanceSuggestionSupport)
    assert isinstance(SQLiteDialect(), PartitionMaintenanceSuggestionSupport)


def test_core_ships_no_default_mixin():
    assert not hasattr(core_mixins, "PartitionMaintenanceSuggestionMixin")


def test_answer_is_frozen_and_uses_the_canonical_vocabulary():
    answer = DummyDialect().suggest_partition_maintenance(
        request_for("build", PartitionStrategy.RANGE)
    )
    assert dataclasses.is_dataclass(answer)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.state = SuggestionValueState.VALUED


def test_every_operation_gets_an_answer_from_both_builtin_backends():
    for operation in PartitionOperation:
        request = request_for(operation.value, PartitionStrategy.RANGE)
        for dialect in (DummyDialect(), SQLiteDialect()):
            answer = dialect.suggest_partition_maintenance(request)
            assert isinstance(answer, PartitionMaintenanceSuggestion)
            assert answer.operation is operation
            assert answer.status is SuggestionAnswerStatus.REFUSED
            assert answer.state is SuggestionValueState.ABSENT
            assert answer.alternatives
            assert answer.reason
            assert answer.reports_cover(request.requested)


def test_helper_returns_none_for_a_refusal_and_a_structural_skip():
    request = request_for("build", PartitionStrategy.RANGE)
    assert partition_suggestion_operations(DummyDialect(), request) is None
    assert partition_suggestion_operations(SQLiteDialect(), request) is None

    class _NoSuggestion:
        pass

    assert partition_suggestion_operations(_NoSuggestion(), request) is None
