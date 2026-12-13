# tests/rhosocial/activerecord_test/feature/basic/ddl/test_partition_suggestion_outcome.py
"""The resolution layer and the canonical value vocabulary stay distinct.

Each operation has its own protocol and its own method. ``implemented=False``
means the backend does not implement that operation's protocol -- a structural
skip, not an ``absent`` value.
"""

import pytest

from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.suggestion import protocols as suggestion_protocols
from rhosocial.activerecord.backend.suggestion import (
    PartitionDetachSuggestion,
    PartitionOperation,
    PartitionRequest,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.migration.manager import TableMigrationManager


class _ActionsDialect(DummyDialect):
    """A dialect whose detach answer offers a concrete expression chain."""

    def suggest_partition_detach(self, request):
        return PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            operations=(Column(self, "created_at"),),
        )


class _RefusingDialect(DummyDialect):
    """A dialect whose detach answer is an explicit refusal."""

    def suggest_partition_detach(self, request):
        return PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=(PartitionOperation.EXCHANGE,),
        )


def test_a_valued_answer_is_actionable():
    request = PartitionRequest.for_detach(PartitionStrategy.RANGE)
    resolution = TableMigrationManager.partition_suggestion_outcome(_ActionsDialect(), request)
    assert resolution.implemented is True
    assert resolution.answer.is_actionable is True
    assert len(resolution.answer.operations) == 1
    operations = TableMigrationManager.partition_suggestion_operations(_ActionsDialect(), request)
    assert len(operations) == 1 and type(operations[0]).__name__ == "Column"


def test_a_refusal_is_absent_with_alternatives():
    request = PartitionRequest.for_detach(PartitionStrategy.RANGE)
    resolution = TableMigrationManager.partition_suggestion_outcome(_RefusingDialect(), request)
    answer = resolution.answer
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.is_actionable is False
    assert answer.alternatives == (PartitionOperation.EXCHANGE,)
    assert (
        TableMigrationManager.partition_suggestion_operations(_RefusingDialect(), request) is None
    )


def test_an_unimplemented_protocol_is_a_structural_skip():
    """SQLite implements no partition protocol, so the point does not exist."""
    request = PartitionRequest.for_detach(PartitionStrategy.RANGE)
    resolution = TableMigrationManager.partition_suggestion_outcome(SQLiteDialect(), request)
    assert resolution.implemented is False
    assert resolution.answer is None
    assert TableMigrationManager.partition_suggestion_operations(SQLiteDialect(), request) is None


def test_a_valued_answer_without_operations_is_rejected():
    with pytest.raises(ValueError, match="valued suggestion must carry"):
        PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
        )


def test_a_non_valued_answer_with_operations_is_rejected():
    with pytest.raises(ValueError, match="must not carry operations"):
        PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
            operations=(object(),),
        )


def test_a_refusal_must_be_absent_with_alternatives():
    with pytest.raises(ValueError, match="must be absent"):
        PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.VALUED,
            alternatives=(PartitionOperation.EXCHANGE,),
        )
    with pytest.raises(ValueError, match="at least one alternative"):
        PartitionDetachSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=(),
        )


def test_every_operation_dispatches_to_its_own_protocol():
    """Protocol presence, including inherited lifecycle points, drives dispatch."""
    dialect = _ActionsDialect()
    for operation in PartitionOperation:
        if operation is PartitionOperation.DETACH:
            continue
        protocol_name = "Partition{}SuggestionSupport".format(
            "".join(part.capitalize() for part in operation.value.split("_"))
        )
        offered = isinstance(dialect, getattr(suggestion_protocols, protocol_name))
        request = PartitionRequest(
            operation=operation,
            strategy=PartitionStrategy.RANGE,
            requested=(),
        )
        resolution = TableMigrationManager.partition_suggestion_outcome(dialect, request)
        assert resolution.implemented is offered, operation
        if offered:
            assert resolution.answer is not None, operation
        else:
            assert resolution.answer is None, operation
