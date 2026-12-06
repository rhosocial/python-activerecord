# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_change_advisory.py
"""The backend-side partition-change advisory, over doubles and no database.

Three things are fixed here. The advisory answers from a dialect and a request
value -- no model, no migration runtime, no connection, because the facts it
needs are the ones a caller can state. Its two questions stay two questions:
one consumes a suggestion, the other asks the capability first. And the three
states never blur, each carrying what an operator would need to act on it.
"""

import pytest

from rhosocial.activerecord.backend.base.partition_change import (
    PARTITION_INTENT_PROTOCOLS,
    advise_partition_change,
    partition_suggestion_outcome,
)
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion.definitions import (
    PartitionBuildSuggestion,
    PartitionPruningFallback,
    PartitionRequest,
    PartitionStrategy,
)


class _NativeDialect(DummyDialect):
    """A dialect that says it partitions natively, and answers nothing."""

    def supports_table_partitioning(self):
        return True

    def supports_automatic_partitioning(self):
        return False


class _AutomaticDialect(_NativeDialect):
    def supports_table_partitioning(self):
        return False

    def supports_automatic_partitioning(self):
        return True


class _UnpartitionedDialect(_NativeDialect):
    """Says it partitions natively, then takes it back.

    Defined as a subclass rather than assigned onto an instance: patching a
    capability switch at run time is what the suggestion rules forbid, and the
    rule is right -- a probe that can be reassigned is not a fixed point.
    """

    def supports_table_partitioning(self):
        return False

    def supports_automatic_partitioning(self):
        return False


class _ActionsDialect(_NativeDialect):
    """Answers build with one expression, and says why for anything else."""

    def suggest_partition_build(self, request):
        return PartitionBuildSuggestion(operations=(_Clause(),))

    def suggest_partition_add(self, request):
        from rhosocial.activerecord.backend.suggestion import PartitionAddSuggestion

        return PartitionAddSuggestion(
            False,
            reason="this engine adds partitions only at CREATE time",
            alternatives=(PartitionPruningFallback.SUPPLY_RANGE,),
        )

    def suggest_partition_drop(self, request):
        from rhosocial.activerecord.backend.suggestion import PartitionDropSuggestion

        # ``None`` operations, not an empty tuple: the backend was asked and
        # says there is nothing to do, which is not a refusal.
        return PartitionDropSuggestion(operations=None)


# A real clause node, so the chain survives the advisory's type filter.
from rhosocial.activerecord.backend.expression.statements.ddl_partition import (  # noqa: E402
    PartitionClause,
)


class _Clause(PartitionClause):
    def __init__(self):
        super().__init__(None, "RANGE", keys=("x",))


def _build_request(**overrides):
    facts = dict(strategy=PartitionStrategy.RANGE, keys=("x",))
    facts.update(overrides)
    return PartitionRequest.for_build(**facts)


class TestAsksTheContract:
    def test_actions_carry_the_chain_the_dialect_returned(self):
        dialect = _ActionsDialect()
        outcome = advise_partition_change(dialect, "build", _build_request())
        assert outcome.state == "actions"
        assert outcome.is_actionable
        assert len(outcome.operations) == 1
        assert outcome.alternatives == ()
        assert "1 operation(s) ready to apply" in outcome.report()

    def test_a_refusal_names_its_reason_and_what_to_do_instead(self):
        outcome = advise_partition_change(
            _ActionsDialect(), "add", PartitionRequest.for_add(PartitionStrategy.RANGE)
        )
        assert outcome.state == "unsupported"
        assert not outcome.is_actionable
        assert outcome.reason == "this engine adds partitions only at CREATE time"
        assert outcome.alternatives == (PartitionPruningFallback.SUPPLY_RANGE,)
        assert "unaddressable" in outcome.report()

    def test_no_action_is_not_a_refusal(self):
        outcome = advise_partition_change(
            _ActionsDialect(), "drop", PartitionRequest.for_drop(PartitionStrategy.RANGE)
        )
        assert outcome.state == "no-action"
        assert not outcome.is_actionable
        assert outcome.operations == ()

    def test_an_unpartitioned_backend_is_never_asked(self):
        outcome = advise_partition_change(_UnpartitionedDialect(), "build", _build_request())
        assert outcome.state == "not-supported"
        assert "no table partitioning" in outcome.reason

    def test_an_engine_managed_backend_is_never_asked(self):
        outcome = advise_partition_change(_AutomaticDialect(), "build", _build_request())
        assert outcome.state == "engine-managed"
        assert "manages partitioning itself" in outcome.reason

    def test_a_dialect_without_the_protocol_is_not_a_refusal(self):
        # A dialect that says it partitions natively but implements no build
        # suggestion: nobody was asked, so nothing was refused. The double is a
        # bare class rather than a DummyDialect, which answers "no" by design.
        dialect = TestTheTwoQuestionsStayApart._NoProtocolDialect()
        outcome = advise_partition_change(dialect, "build", _build_request())
        assert outcome.state == "no-protocol"
        assert "does not implement" in outcome.reason
        assert outcome.operations is False
        assert "unaddressable" in outcome.report()

    def test_an_unknown_intent_is_a_callers_mistake(self):
        with pytest.raises(ValueError, match="unknown partition change intent"):
            advise_partition_change(_ActionsDialect(), "invented", _build_request())

    def test_every_intent_has_a_protocol_and_scheme_change_is_absent(self):
        assert len(PARTITION_INTENT_PROTOCOLS) == 8
        assert "scheme_change" not in PARTITION_INTENT_PROTOCOLS


class TestTheTwoQuestionsStayApart:
    """One consumes a suggestion; the other asks the capability first."""

    class _NoProtocolDialect:
        """Says it partitions natively, implements no suggestion at all.

        Deliberately not a ``DummyDialect``: the dummy implements every
        suggestion protocol by design and answers the "no" state, so it would
        make "no protocol" indistinguishable from "answered nothing".
        """

        def supports_table_partitioning(self):
            return True

        def supports_automatic_partitioning(self):
            return False

    def test_a_suggestion_is_consumed_without_the_capability_gate(self):
        # A dialect that partitions natively but implements no build suggestion:
        # the suggestion half reports no-protocol, and says so even though the
        # capability is NATIVE -- the two questions are not the same question.
        dialect = self._NoProtocolDialect()
        outcome = partition_suggestion_outcome(dialect, "build", _build_request())
        assert outcome.state == "no-protocol"

        # The same dialect through the planning question keeps the capability
        # part of the answer, which is the whole point of asking it here.
        planned = advise_partition_change(dialect, "build", _build_request())
        assert planned.state == "no-protocol"
        assert planned.capability.value == "native"

    def test_the_capability_gate_answers_before_asking_the_suggestion(self):
        asked = []

        class _Recording(_ActionsDialect):
            """Records the ask, and reports itself engine-managed."""

            def supports_table_partitioning(self):
                return False

            def supports_automatic_partitioning(self):
                return True

            def suggest_partition_build(self, request):
                asked.append(request)
                return super().suggest_partition_build(request)

        advise_partition_change(_Recording(), "build", _build_request())
        assert asked == []
