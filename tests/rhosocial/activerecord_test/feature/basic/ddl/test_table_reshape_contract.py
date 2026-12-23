# tests/rhosocial/activerecord_test/feature/basic/ddl/test_table_reshape_contract.py
"""The table-reshape request/answer contract.

Offline only.  The values are dialect-neutral; concrete backends fill them in
their own suggestion implementations.  These tests pin the shape invariants
that make a satisfied answer executable and a refusal explicit.
"""

from types import SimpleNamespace

import pytest

from rhosocial.activerecord.backend.suggestion import (
    ChangePointFallback,
    DataCopyRequest,
    DataCopyRoute,
    DataCopySuggestion,
    IdentityPolicy,
    NativeRebuildPlan,
    ReshapeMode,
    ReshapeProperty,
    ReshapeRoute,
    ReshapeStep,
    ReshapeStepRole,
    SuggestionAnswerStatus,
    SuggestionPropertyReport,
    SuggestionValueState,
    SwapStrategy,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapRequest,
    TableSwapSuggestion,
)


def _swap_value(*, window: str = ""):
    return TableSwapSuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        strategy=SwapStrategy.ATOMIC_MULTI_RENAME,
        atomic=True,
        window=window,
        steps=(
            ReshapeStep(ReshapeStepRole.SWAP_BEFORE, object(), "t"),
            ReshapeStep(ReshapeStepRole.SWAP_AFTER, object(), "t"),
        ),
        statements=(object(), object()),
    )


def _copy_value(*, route=DataCopyRoute.INSERT_SELECT, **kwargs):
    return DataCopySuggestion(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        route=route,
        chunk_key=kwargs.pop("chunk_key", ("id",)),
        batch_limit=kwargs.pop("batch_limit", 1000),
        **kwargs,
    )


def _reshape_value(**kwargs):
    values = {
        "status": SuggestionAnswerStatus.SATISFIED,
        "state": SuggestionValueState.VALUED,
        "mode": ReshapeMode.RESHAPE,
        "route": ReshapeRoute.SHADOW,
        "swaps": (_swap_value(),),
        "copies": (_copy_value(),),
        "steps": (ReshapeStep(ReshapeStepRole.CREATE_STAGING, object(), "t"),),
        "statements": (object(),),
    }
    values.update(kwargs)
    return TableReshapeSuggestion(**values)


def test_str_enums_carry_their_words():
    assert str(ReshapeMode.SPLIT) == "split"
    assert str(SwapStrategy.SWAP_WITH) == "swap_with"
    assert str(ReshapeProperty.ROUTE) == "route"


def test_request_shape_names_the_mode_cardinality():
    one = (object(),)
    two = (object(), object())

    assert TableReshapeRequest(ReshapeMode.RESHAPE, one, one).mode is ReshapeMode.RESHAPE
    assert TableReshapeRequest(ReshapeMode.SPLIT, one, two).mode is ReshapeMode.SPLIT
    assert TableReshapeRequest(ReshapeMode.MERGE, two, one).mode is ReshapeMode.MERGE

    with pytest.raises(ValueError, match="one source and one target"):
        TableReshapeRequest(ReshapeMode.RESHAPE, one, two)
    with pytest.raises(ValueError, match="at least two targets"):
        TableReshapeRequest(ReshapeMode.SPLIT, one, one)
    with pytest.raises(ValueError, match="at least two sources"):
        TableReshapeRequest(ReshapeMode.MERGE, one, one)


def test_request_counts_match_their_tuples():
    two = (object(), object(), object())
    with pytest.raises(ValueError, match="target_declarations"):
        TableReshapeRequest(
            ReshapeMode.SPLIT,
            (object(),),
            (object(), object()),
            target_declarations=two,
        )
    with pytest.raises(ValueError, match="split_rules"):
        TableReshapeRequest(
            ReshapeMode.SPLIT,
            (object(),),
            (object(), object()),
            split_rules=two,
        )
    with pytest.raises(ValueError, match="merge_rules"):
        TableReshapeRequest(
            ReshapeMode.MERGE,
            (object(), object(), object()),
            (object(),),
            merge_rules=(object(), object()),
        )
    with pytest.raises(ValueError, match="staging_names"):
        TableReshapeRequest(
            ReshapeMode.SPLIT,
            (object(),),
            (object(), object()),
            staging_names=( "s ",),
        )
    with pytest.raises(ValueError, match="backup_names"):
        TableReshapeRequest(
            ReshapeMode.MERGE,
            (object(), object()),
            (object(),),
            backup_names=("b",),
        )


def test_swap_request_distinguishes_replace_from_new_name():
    old = SimpleNamespace(name="orders")

    replace = TableSwapRequest(
        staging_name="orders__new", table=old, backup_name="orders__old"
    )
    assert replace.resolved_final_name == "orders"

    branch = TableSwapRequest(staging_name="orders_2026_01", final_name="orders_2026_01")
    assert branch.resolved_final_name == "orders_2026_01"

    with pytest.raises(ValueError, match="backup name"):
        TableSwapRequest(staging_name="orders__new", table=old)
    with pytest.raises(ValueError, match="no old table"):
        TableSwapRequest(staging_name="s", final_name="t", backup_name="b")


def test_swap_valued_answer_carries_its_chain():
    answer = _swap_value()
    assert answer.is_actionable
    assert answer.atomic

    with pytest.raises(ValueError, match="statement chain"):
        TableSwapSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=SwapStrategy.ATOMIC_MULTI_RENAME,
            steps=(ReshapeStep(ReshapeStepRole.SWAP_BEFORE, object(), "t"),),
        )
    with pytest.raises(ValueError, match="must carry its statement"):
        TableSwapSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=SwapStrategy.ATOMIC_MULTI_RENAME,
            steps=(ReshapeStep(ReshapeStepRole.SWAP_BEFORE, None, "t"),),
            statements=(object(),),
        )
    with pytest.raises(ValueError, match="window"):
        TableSwapSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=SwapStrategy.SEQUENTIAL_WINDOW,
            steps=(ReshapeStep(ReshapeStepRole.SWAP_BEFORE, object(), "t"),),
            statements=(object(),),
        )


def test_swap_refusal_is_explicit_and_empty():
    answer = TableSwapSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        strategy=SwapStrategy.UNSUPPORTED,
        reason="this backend cannot rename tables",
        alternatives=(ChangePointFallback.MIGRATION,),
    )
    assert not answer.is_actionable
    with pytest.raises(ValueError, match="alternative"):
        TableSwapSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            strategy=SwapStrategy.UNSUPPORTED,
            reason="no",
        )
    with pytest.raises(ValueError, match="payload"):
        TableSwapSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            strategy=SwapStrategy.UNSUPPORTED,
            reason="no",
            alternatives=(ChangePointFallback.MIGRATION,),
            statements=(object(),),
        )


def test_copy_insert_select_names_its_chunk_key():
    answer = _copy_value()
    assert answer.is_actionable
    # AR builds the INSERT ... SELECT batches; the backend supplies only the
    # route and the chunk/batch limits.
    assert answer.copy_statements == ()

    with pytest.raises(ValueError, match="chunk key"):
        DataCopySuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            route=DataCopyRoute.INSERT_SELECT,
        )


def test_copy_exchange_must_carry_its_statements():
    answer = _copy_value(
        route=DataCopyRoute.PARTITION_EXCHANGE,
        chunk_key=(),
        batch_limit=None,
        copy_statements=(object(),),
    )
    assert answer.is_actionable
    assert answer.identity_policy is IdentityPolicy.PRESERVE

    with pytest.raises(ValueError, match="must carry its statements"):
        DataCopySuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            route=DataCopyRoute.PARTITION_EXCHANGE,
        )


def test_copy_refusal_is_explicit():
    answer = DataCopySuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        route=DataCopyRoute.UNSUPPORTED,
        reason="online copy is not implemented",
        alternatives=(ChangePointFallback.MIGRATION,),
    )
    assert not answer.is_actionable
    with pytest.raises(ValueError, match="alternative"):
        DataCopySuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            route=DataCopyRoute.UNSUPPORTED,
            reason="online copy is not implemented",
        )


def test_reshape_native_route_carries_the_native_plan():
    answer = _reshape_value(
        route=ReshapeRoute.NATIVE,
        swaps=(),
        copies=(),
        steps=(),
        statements=(),
        native=NativeRebuildPlan(
            statements=(object(),),
            atomic=True,
            online=False,
            locks="SHARE ROW EXCLUSIVE",
            space="size of the target table",
            rollback_statements=(object(),),
            reason="backend rewrite",
        ),
    )
    assert answer.is_actionable

    with pytest.raises(ValueError, match="NativeRebuildPlan"):
        _reshape_value(
            route=ReshapeRoute.NATIVE,
            swaps=(),
            copies=(),
            steps=(),
            statements=(),
            native=None,
        )


def test_reshape_shadow_route_needs_swap_and_copy():
    answer = _reshape_value()
    assert answer.is_actionable

    with pytest.raises(ValueError, match="swap"):
        _reshape_value(swaps=())
    with pytest.raises(ValueError, match="copy"):
        _reshape_value(copies=())


def test_reshape_refusal_is_explicit_and_empty():
    answer = TableReshapeSuggestion(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        mode=ReshapeMode.SPLIT,
        route=ReshapeRoute.SPLIT_MERGE,
        reason="this backend cannot split tables",
        alternatives=(ChangePointFallback.MIGRATION,),
    )
    assert not answer.is_actionable
    with pytest.raises(ValueError, match="alternative"):
        TableReshapeSuggestion(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            mode=ReshapeMode.SPLIT,
            route=ReshapeRoute.SPLIT_MERGE,
            reason="this backend cannot split tables",
        )


def test_reshape_steps_must_carry_statements():
    with pytest.raises(ValueError, match="carry its statement"):
        _reshape_value(
            steps=(ReshapeStep(ReshapeStepRole.CREATE_STAGING, None, "t"),)
        )


def test_reshape_property_reports_cover_requested_names():
    answer = _reshape_value(
        property_reports=(
            SuggestionPropertyReport("route", True),
            SuggestionPropertyReport("swap", True),
        )
    )
    assert answer.reports_cover((ReshapeProperty.ROUTE, ReshapeProperty.SWAP))
    assert not answer.reports_cover((ReshapeProperty.ROUTE, ReshapeProperty.COPY))


def test_split_and_merge_requests_carry_their_side_rules():
    split = TableReshapeRequest(
        ReshapeMode.SPLIT,
        (object(),),
        (object(), object()),
        staging_names=("s1", "s2"),
        backup_names=("b1",),
        split_rules=(object(), object()),
    )
    assert split.mode is ReshapeMode.SPLIT
    assert len(split.split_rules) == 2

    merge = TableReshapeRequest(
        ReshapeMode.MERGE,
        (object(), object()),
        (object(),),
        staging_names=("s1",),
        backup_names=("b1", "b2"),
        merge_rules=(object(), object()),
    )
    assert merge.mode is ReshapeMode.MERGE
    assert len(merge.merge_rules) == 2


def test_data_copy_request_rejects_bad_mappings():
    with pytest.raises(TypeError, match="pairs"):
        DataCopyRequest(source=object(), target=object(), columns=(("a",),))
    with pytest.raises(ValueError, match="positive int"):
        DataCopyRequest(source=object(), target=object(), batch_size=0)
    with pytest.raises(TypeError, match="non-empty names"):
        DataCopyRequest(source=object(), target=object(), chunk_key=("",))
