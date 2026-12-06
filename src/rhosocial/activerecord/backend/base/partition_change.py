# src/rhosocial/activerecord/backend/base/partition_change.py
"""The partition-lifecycle advisory, in the backend layer.

Sibling of :mod:`partition_pruning`, and the same shape on purpose: ask a
question the contract can answer, hand back the answer, and stop there. This
module never executes, never words a message, and never knows who is asking. A
caller reads the states and decides what to do with them.

Two questions live here, and they are kept apart because they are asked of
different things:

* :func:`partition_suggestion_outcome` consumes **one** suggestion -- a dialect
  that implements the protocol, answered. A dialect that implements none is
  ``no-protocol``, not a refusal: nobody was asked, so nothing was refused. It
  applies no capability gate, because whether the engine partitions at all is a
  separate question, and a caller that has already asked it should not hear the
  answer twice.
* :func:`advise_partition_change` plans **one intent for one dialect** -- it asks
  the capability question first, and only then the suggestion. An engine that
  manages partitioning itself has no partition DDL to address, and a backend
  with no partitioning has nothing to advise about, so neither is asked a
  lifecycle question at all and no suggestion is invented for them.

Three answers stay three different things: ``actions`` (an expression chain the
caller may execute), ``no-action`` (nothing needs doing), and
``unsupported`` / ``no-protocol`` (the verb is refused, or nobody implements it).
A refusal carries its reason and its alternatives, which is what a caller shows
an operator instead of a guess.

Nothing here renders SQL and nothing here executes: the chain is exactly the one
the dialect returned, and what happens to it is the caller's decision -- render
it under a dry run, or authorize and execute it.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

from ..dialect.partition_capability import (
    PartitionCapability,
    resolve_partition_capability,
)
from ..expression.bases import BaseExpression
from ..suggestion import protocols as _protocols
from ..suggestion.definitions import (
    PARTITION_STATE_REASONS,
    PartitionChangeOutcome,
    PartitionChangeState,
    PartitionRequest,
    PartitionSuggestionOutcome,
)

#: Intent -> the protocol that answers it and the method that carries the
#: answer. The vocabulary is the shared one: a caller names an intent, and the
#: protocol is looked up here rather than spelled at every call site.
#:
#: ``scheme_change`` is deliberately absent: it is answered from a model
#: declaration diff, which is a different caller's question, not one this
#: advisory can be asked directly.
PARTITION_INTENT_PROTOCOLS: Dict[str, Tuple[str, str]] = {
    "build": ("PartitionBuildSuggestionSupport", "suggest_partition_build"),
    "add": ("PartitionAddSuggestionSupport", "suggest_partition_add"),
    "drop": ("PartitionDropSuggestionSupport", "suggest_partition_drop"),
    "split": ("PartitionSplitSuggestionSupport", "suggest_partition_split"),
    "merge": ("PartitionMergeSuggestionSupport", "suggest_partition_merge"),
    "retention": ("PartitionRetentionSuggestionSupport", "suggest_partition_retention"),
    "table_alter": ("PartitionTableAlterSuggestionSupport", "suggest_partition_table_alter"),
    "table_drop": ("PartitionTableDropSuggestionSupport", "suggest_partition_table_drop"),
}

__all__ = [
    "PARTITION_INTENT_PROTOCOLS",
    "partition_suggestion_outcome",
    "advise_partition_change",
]


def partition_suggestion_outcome(
    dialect: Any, intent: str, request: PartitionRequest
) -> PartitionSuggestionOutcome:
    """Consume one partition suggestion, keeping all three states distinct.

    Unlike a caller that reads ``suggest_partition_<intent>`` and collapses
    ``False`` into ``None``, this never loses the difference between
    "explicitly unsupported" and "no action", and a dialect without the
    protocol is reported as ``no-protocol`` rather than answered at all.
    """
    try:
        protocol_name, method_name = PARTITION_INTENT_PROTOCOLS[intent]
    except KeyError as exc:
        raise ValueError(f"unknown partition suggestion intent: {intent!r}") from exc
    protocol = getattr(_protocols, protocol_name, None)
    if protocol is None or not isinstance(dialect, protocol):
        return PartitionSuggestionOutcome(state=PartitionChangeState.NO_PROTOCOL)

    suggestion = getattr(dialect, method_name)(request)
    operations = getattr(suggestion, "operations", None)
    # Keep the operator-facing parts of the answer: a refusal without its
    # alternatives is indistinguishable from "nothing to do" to a caller.
    extras = {
        "alternatives": tuple(getattr(suggestion, "alternatives", None) or ()),
        "reason": getattr(suggestion, "reason", "") or "",
        "property_reports": tuple(getattr(suggestion, "property_reports", None) or ()),
    }
    if isinstance(operations, (list, tuple)):
        exprs = tuple(expr for expr in operations if isinstance(expr, BaseExpression))
        return PartitionSuggestionOutcome(state="actions", operations=exprs, **extras)
    if operations is False:
        return PartitionSuggestionOutcome(state="unsupported", **extras)
    return PartitionSuggestionOutcome(state="no-action", **extras)


def advise_partition_change(
    dialect: Any, intent: str, request: PartitionRequest
) -> PartitionChangeOutcome:
    """Answer one partition lifecycle intent for *dialect*, or say why not.

    The capability is read before the suggestion: an engine-managed or
    unpartitioned one is never asked a lifecycle question, and the outcome says
    which of the two it was rather than blurring them.

    Returns the outcome; the caller decides what it is worth. Raises
    ``ValueError`` for an intent this advisory does not know -- a spelling is a
    caller's mistake and must not be answered as "unsupported".
    """
    try:
        _protocol_name, _method_name = PARTITION_INTENT_PROTOCOLS[intent]
    except KeyError as exc:
        raise ValueError(f"unknown partition change intent: {intent!r}") from exc

    capability = resolve_partition_capability(dialect)
    if capability is PartitionCapability.AUTOMATIC:
        return PartitionChangeOutcome(
            capability=capability,
            operations=False,
            state=PartitionChangeState.ENGINE_MANAGED,
            intent=intent,
            reason=PARTITION_STATE_REASONS["engine-managed"],
        )
    if capability is not PartitionCapability.NATIVE:
        return PartitionChangeOutcome(
            capability=capability,
            operations=False,
            state=PartitionChangeState.NOT_SUPPORTED,
            intent=intent,
            reason=PARTITION_STATE_REASONS["not-supported"],
        )

    outcome = partition_suggestion_outcome(dialect, intent, request)
    # The sentinel distinguishes "nothing to do" from "cannot be addressed":
    # a refusal keeps it so a report can say unaddressable and name the reason,
    # and an empty chain from a backend that did answer stays an empty chain.
    try:
        state = PartitionChangeState(outcome.state)
    except ValueError:
        # The resolution layer's own "no-protocol", which this vocabulary also
        # names: one spelling, mapped once, so the two cannot drift apart.
        state = PartitionChangeState.NO_PROTOCOL
    if state is PartitionChangeState.ACTIONS:
        operations: Any = outcome.operations
    elif state is PartitionChangeState.NO_ACTION:
        operations = ()
    else:
        operations = False
    return PartitionChangeOutcome(
        capability=capability,
        operations=operations,
        state=state,
        intent=intent,
        reason=outcome.reason or PARTITION_STATE_REASONS.get(state.value, ""),
        alternatives=outcome.alternatives,
    )
