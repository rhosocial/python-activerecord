# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_service_contract.py
"""The PartitionService contract stays thin and off the default path.

It is the single ActiveRecord-side composition point for the later partition
phase: capability first, then at most one suggestion. These tests pin the two
structural rules that phase depends on -- no suggestion is called for AUTOMATIC
or UNSUPPORTED targets, and "no protocol" is a structural skip rather than an
``absent`` value.
"""

from typing import Optional

import pytest

from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.statements import PartitionByRangeClause
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion import (
    PartitionBuildSuggestion,
    PartitionOperation,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.base.partition import PartitionService
from rhosocial.activerecord.model import ActiveRecord


class _Declared(ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "events"

    id: Optional[int] = None
    created_at: str = ""

    @classmethod
    def table_partition(cls):
        return PartitionByRangeClause(None, keys=[Column(None, "created_at")])


class _Recording(DummyDialect):
    """A dialect with a scripted native answer that records every call."""

    def __init__(self, *, native: bool):
        super().__init__()
        self.native = native
        self.calls = []

    def supports_table_partitioning(self) -> bool:
        return self.native

    def suggest_partition_build(self, request):
        self.calls.append(request)
        return PartitionBuildSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
        )


class _Automatic(_Recording):
    def __init__(self):
        super().__init__(native=False)

    def supports_automatic_partitioning(self) -> bool:
        return True


class _NativeNoBuild(DummyDialect):
    """A capable dialect that does not implement the build protocol."""

    def supports_table_partitioning(self) -> bool:
        return True


@pytest.mark.parametrize(
    "dialect",
    [_Automatic(), _Recording(native=False)],
    ids=["automatic", "unsupported"],
)
def test_capability_gate_never_calls_a_build_suggestion(dialect):
    outcome = PartitionService.build(_Declared, dialect)

    assert outcome.kind == "not-applicable"
    assert outcome.implemented is False
    assert outcome.state is None
    assert dialect.calls == []


def test_missing_protocol_is_a_structural_skip_not_absent():
    outcome = PartitionService.build(_Declared, _NativeNoBuild())

    assert outcome.kind == "not-implemented"
    assert outcome.implemented is False
    assert outcome.state is None
    assert outcome.is_absent is False


def test_build_request_carries_model_facts_only():
    request = PartitionService.build_request(_Declared, _Recording(native=True))

    assert request.operation is PartitionOperation.BUILD
    assert request.strategy == "RANGE"
    assert [key.name for key in request.keys] == ["created_at"]
    assert request.source == "events"
    assert request.table is None
