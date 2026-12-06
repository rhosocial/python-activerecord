# src/rhosocial/activerecord/cli/commands/partition.py
"""The ``partition`` command group: partition lifecycle intents.

Eight intents, one shared request object, one outcome surface -- the same
shapes ``MigrationContext.plan_partition_change`` already speaks. The CLI adds
only the three things a caller needs at a terminal: a way to name the request,
a way to see the plan before it runs, and a way to authorise the destructive
ones.

Nothing engine-specific lives here. A dialect whose capability is not NATIVE
answers with the engine-managed / not-supported outcome: the report is printed
and nothing runs. A verb the engine refuses is a report with its alternatives,
never an invented statement. The destructive verbs reuse the CLI's existing
confirmation vocabulary (``--yes`` / ``confirm``), not a second one.
"""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from ...backend.suggestion.definitions import (
    PartitionMode,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
)
from ..errors import EXIT_USAGE, CLIError
from ..interaction import confirm
from ..runtime import RuntimeContext

#: The intents, in parser and ``--help`` order. ``scheme_change`` is absent on
#: purpose: it is answered from a model-declaration diff, which is the
#: ``migrate`` group's domain, not a directly-asked intent.
INTENTS: Tuple[str, ...] = (
    "build",
    "add",
    "drop",
    "split",
    "merge",
    "retention",
    "table_alter",
    "table_drop",
)

#: The intents whose execution changes partitioning that already exists. These
#: are the ones the confirmation gate applies to.
_DESTRUCTIVE_INTENTS = frozenset(
    {"drop", "split", "merge", "retention", "table_alter", "table_drop"}
)


def _word(value: Any, label: str) -> str:
    """One identifier word, as the caller spelled it."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        raise CLIError(f"{label} must not be empty", exit_code=EXIT_USAGE)
    return text


def _strategy_word(value: Any, label: str) -> PartitionStrategy:
    try:
        return PartitionStrategy(_word(value, label))
    except ValueError as exc:
        raise CLIError(
            f"unknown {label} {value!r}; the words are "
            f"{sorted(member.value for member in PartitionStrategy)}",
            exit_code=EXIT_USAGE,
        ) from exc


def _strategy(args) -> PartitionStrategy:
    """The scheme word, resolved against core's vocabulary."""
    return _strategy_word(getattr(args, "strategy", None), "--strategy")


def _mode(args) -> Optional[PartitionMode]:
    value = getattr(args, "mode", None)
    if value is None:
        return None
    try:
        return PartitionMode(str(value))
    except ValueError as exc:
        raise CLIError(
            f"unknown --mode {value!r}; the words are "
            f"{sorted(member.value for member in PartitionMode)}",
            exit_code=EXIT_USAGE,
        ) from exc


def _words(value: Any, label: str) -> Tuple[str, ...]:
    """Repeated identifier words (``--key a --key b``), in caller order."""
    if value is None:
        return ()
    items = value if isinstance(value, (list, tuple)) else (value,)
    return tuple(_word(item, label) for item in items)


def _subpartition(args) -> Optional[PartitionSubpartition]:
    strategy = getattr(args, "subpartition_by", None)
    if strategy is None:
        return None
    count = getattr(args, "subpartition_count", None)
    return PartitionSubpartition(
        strategy=_strategy_word(strategy, "--subpartition-by"),
        count=int(count) if count is not None else None,
    )


def _count(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise CLIError(f"invalid count {value!r}", exit_code=EXIT_USAGE) from exc


def build_request(args) -> PartitionRequest:
    """Map the parsed arguments onto the intent's shared request.

    Only identifiers, counts and declared words travel: the suggestion layer
    decides what it can answer, and a value it cannot read surfaces as a
    refusal with a reason rather than a guess made here.
    """
    strategy = _strategy(args)
    table = getattr(args, "table", None)
    keys = _words(getattr(args, "key", None), "--key")
    definitions = _words(getattr(args, "definition", None), "--definition")
    names = _words(getattr(args, "name", None), "--name")
    target = _words(getattr(args, "target", None), "--target")
    cluster_keys = _words(getattr(args, "cluster_key", None), "--cluster-key")
    subpartition = _subpartition(args)
    source = getattr(args, "source", None)
    intent = args.command

    if intent == "build":
        return PartitionRequest.for_build(
            strategy,
            keys=keys,
            definitions=definitions,
            count=_count(getattr(args, "count", None)),
            subpartition=subpartition,
            interval=getattr(args, "interval", None),
            cluster_keys=cluster_keys,
            source=source if source is None else _word(source, "--source"),
        )
    if intent == "add":
        return PartitionRequest.for_add(
            strategy,
            table=table,
            definitions=definitions,
            subpartition=subpartition,
        )
    if intent == "drop":
        return PartitionRequest.for_drop(strategy, table=table, names=names)
    if intent == "split":
        return PartitionRequest.for_split(
            strategy,
            table=table,
            source=source if source is None else _word(source, "--source"),
            target=target,
        )
    if intent == "merge":
        return PartitionRequest.for_merge(
            strategy,
            table=table,
            source=source if source is None else _word(source, "--source"),
            target=target,
        )
    if intent == "retention":
        return PartitionRequest.for_retention(
            strategy,
            table=table,
            definitions=definitions,
            cutoff=getattr(args, "cutoff", None),
        )
    if intent == "table_alter":
        return PartitionRequest.for_table_alter(
            strategy,
            table=table,
            count=_count(getattr(args, "count", None)),
            mode=_mode(args),
        )
    return PartitionRequest.for_table_drop(strategy, table=table)


def _context(ctx: RuntimeContext):
    """The schema-change planning context over the model's own backend.

    The async twin gets ``AsyncMigrationContext``: its ``apply_change`` is a
    coroutine, and handing the synchronous one to the awaited path fails at
    the first write -- a plan that looks decided and then cannot be applied.
    """
    from ...migration.context import AsyncMigrationContext, MigrationContext

    backend = ctx.model.backend()
    if backend is None:
        raise CLIError("the model has no backend; pass the connection arguments")
    if getattr(ctx, "is_async", False):
        return AsyncMigrationContext(backend, dry_run=bool(getattr(ctx.args, "dry_run", False)))
    return MigrationContext(backend, dry_run=bool(getattr(ctx.args, "dry_run", False)))


def _model_table(model) -> Optional[str]:
    """The table a model maps to, in either of the two shapes core allows.

    A model either declares ``__table_name__`` directly or overrides the
    ``table_name`` classmethod; both are read, so the default below works for
    every model rather than for the attribute spelling alone.
    """
    attribute = getattr(model, "__table_name__", None)
    if isinstance(attribute, str) and attribute:
        return attribute
    method = getattr(model, "table_name", None)
    if callable(method):
        try:
            name = method()
        except Exception:  # noqa: BLE001 - a model's own failure is not ours to crash on
            return None
        if isinstance(name, str) and name:
            return name
    return None


def _resolve_table(ctx: RuntimeContext) -> None:
    """Fill the intent's table from the model when the caller left it unset.

    The parser leaves ``--table`` empty rather than guessing, and every
    suggestion refuses a nameless table -- so the documented default ("the
    model's table") is filled in here, from the model this command already
    resolved, instead of being a promise only the help text made.
    """
    if getattr(ctx.args, "table", None):
        return
    table = _model_table(ctx.model)
    if table:
        ctx.args.table = table


def _emit(ctx: RuntimeContext, outcome, statements: List[tuple], applied: int) -> int:
    """Print the plan, then what happened to it."""
    dry_run = bool(getattr(ctx.args, "dry_run", False))
    if getattr(ctx.args, "output", "text") == "json":
        import json

        payload = {
            "command": "partition",
            "intent": outcome.intent,
            "capability": str(outcome.capability),
            "state": outcome.state,
            "report": outcome.report(),
            # Under a dry run nothing is applied: the render count is what
            # the statements list carries, and "applied" must not claim a
            # write that never happened.
            "applied": 0 if dry_run else applied,
        }
        if getattr(ctx.args, "dry_run", False):
            payload["statements"] = [{"sql": sql, "params": params} for sql, params in statements]
        print(json.dumps(payload, ensure_ascii=False, default=str))
        return 0

    print(outcome.report())
    # A live apply records no rendered SQL -- the context keeps the render for
    # the dry run -- so the count is the only trace of what ran. A refusal
    # applied nothing and says so in its report already.
    for sql, params in statements:
        if params:
            print(f"-- {sql}  params={params}")
        else:
            print(f"-- {sql}")
    if dry_run:
        print(f"-- {len(statements)} statement(s) rendered; no changes written")
    elif applied:
        print(f"{applied} statement(s) applied")
    return 0


def _confirm_destructive(ctx: RuntimeContext) -> bool:
    """Whether this invocation would change live partitioning, and asks once."""
    if ctx.args.command not in _DESTRUCTIVE_INTENTS:
        return False
    if getattr(ctx.args, "dry_run", False):
        # Nothing is written under dry-run, so the render is always safe:
        # the point of the dry run is to show what the destructive verb
        # would do, refusal included.
        return True
    confirm(
        f"partition {ctx.args.command} on this backend changes live " "partitioning; continue?",
        ctx.args,
    )
    return True


def _plan_and_apply_sync(ctx: RuntimeContext) -> int:
    _resolve_table(ctx)
    request = build_request(ctx.args)
    context = _context(ctx)
    outcome = context.plan_partition_change(ctx.args.command, request)
    dry_run = bool(getattr(ctx.args, "dry_run", False))
    if not outcome.is_actionable:
        # Nothing to apply. A dry run still shows what the plan holds; a
        # live run reports the refusal and writes nothing.
        if dry_run:
            context.apply_change(
                outcome,
                allow_incomplete=True,
                authorized_destructive=True,
            )
        return _emit(ctx, outcome, context.dry_run_sql, 0)
    destructive = _confirm_destructive(ctx)
    applied = context.apply_change(
        outcome,
        allow_incomplete=dry_run,
        authorized_destructive=destructive,
    )
    return _emit(ctx, outcome, context.dry_run_sql, applied)


async def _plan_and_apply_async(ctx: RuntimeContext) -> int:
    _resolve_table(ctx)
    request = build_request(ctx.args)
    context = _context(ctx)
    outcome = context.plan_partition_change(ctx.args.command, request)
    dry_run = bool(getattr(ctx.args, "dry_run", False))
    if not outcome.is_actionable:
        if dry_run:
            await context.apply_change(
                outcome,
                allow_incomplete=True,
                authorized_destructive=True,
            )
        return _emit(ctx, outcome, context.dry_run_sql, 0)
    destructive = _confirm_destructive(ctx)
    applied = await context.apply_change(
        outcome,
        allow_incomplete=dry_run,
        authorized_destructive=destructive,
    )
    return _emit(ctx, outcome, context.dry_run_sql, applied)


SYNC_HANDLERS = {"partition": _plan_and_apply_sync}
ASYNC_HANDLERS = {"partition": _plan_and_apply_async}


__all__ = [
    "INTENTS",
    "SYNC_HANDLERS",
    "ASYNC_HANDLERS",
    "build_request",
]
