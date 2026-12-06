# Partition maintenance

`partition` plans one partition lifecycle intent, reports what the backend says
about it, and applies it only when you authorise it. The command group lives in
core and every backend that can address partition DDL registers it, so the
verbs and the flags are the same everywhere; what differs between databases is
what their suggestion layer answers.

Three things happen in a fixed order, and the order is the safety:

1. **The plan is asked for first.** Nothing is written to learn it.
2. **A destructive intent asks for confirmation** before anything changes. A
   non-interactive run refuses with exit code 5 unless `--yes` is given.
3. **`--dry-run` renders the plan and writes nothing** — including the plans of
   verbs you would never run, so a dry run is a safe way to read an answer.

The command never invents SQL. When the engine cannot answer a verb, the report
says so and names the alternatives the backend offered; when the engine manages
partitioning itself, the report says that instead.

## Reading the report

Every intent prints one report line before anything else:

```text
Partition change 'drop': capability=native, state=actions; 2 operation(s) ready to apply.
Partition change 'split': capability=native, state=unsupported; unaddressable; ...
```

- `capability` — how this backend relates to partitioning: `native` (DDL exists
  and is addressable), `automatic` (the engine partitions and manages storage
  itself), or `unsupported` (no partitioning at all).
- `state` — the answer for this verb: `actions` (statements ready), `no-action`
  (nothing to do), or `unsupported` (a refusal, with its `reason` and
  `alternatives` printed after it).

A refusal is a result, not a failure: the exit code is 0 and nothing was run.

## The verbs

All verbs take `--strategy` (the scheme the intent speaks about) and `--table`
(the table it addresses; the model's table by default). `--strategy` accepts
core's vocabulary — `RANGE`, `RANGE COLUMNS`, `LIST`, `LIST COLUMNS`, `HASH`,
`KEY`, `LINEAR HASH`, `LINEAR KEY`, `INTERVAL`, `REFERENCE`, `EXPRESSION` — and
a scheme the backend does not implement is answered as a refusal rather than a
usage error, because "you asked for HASH on an engine that has none" is a fact
about the engine, not a spelling mistake.

| Verb | Purpose | Its own options |
|------|---------|-----------------|
| `build` | Declare a partitioned table at CREATE time | `--key`, `--definition`, `--count`, `--subpartition-by`, `--subpartition-count`, `--interval`, `--cluster-key`, `--source` |
| `add` | Add a partition to an existing table | `--definition`, `--name`, `--subpartition-by`, `--subpartition-count` |
| `drop` | Drop partitions | `--name` |
| `split` | Split one partition into replacements | `--source`, `--target` |
| `merge` | Merge adjacent partitions | `--source`, `--target` |
| `retention` | Retire partitions older than a cutoff | `--definition`, `--cutoff` |
| `table_alter` | Change the table's partitioning scheme | `--mode`, `--count` |
| `table_drop` | Drop the whole partitioned table | — |

`drop`, `split`, `merge`, `retention`, `table_alter` and `table_drop` change
partitioning that already exists, so they carry `--yes`. `build` and `add`
declare partitioning and do not.

`--key`, `--definition`, `--name` and `--target` are repeatable.

## Examples

```bash
# Render a CREATE-time partition clause, writing nothing
rhosocial-activerecord partition build --strategy RANGE \
  --model app.models:Event --table events \
  --key created_day --definition "PARTITION p0 VALUES LESS THAN (10)" --dry-run

# Add a partition (asks before changing anything)
rhosocial-activerecord partition add --strategy RANGE \
  --model app.models:Event --table events \
  --definition "PARTITION p1 VALUES LESS THAN (20)" --yes

# Retire partitions older than a cutoff
rhosocial-activerecord partition retention --strategy RANGE \
  --model app.models:Event --table events --cutoff 2026-01-01 --yes
```

A dry run prints the report, then each rendered statement prefixed with `-- `,
then `N statement(s) rendered; no changes written`. A live apply prints the
report and `N statement(s) applied`; it does not echo the SQL, because a
statement that already ran is not a plan.

## Machine-readable output

`-o json` prints one payload:

```json
{
  "command": "partition",
  "intent": "table_drop",
  "capability": "native",
  "state": "actions",
  "report": "Partition change 'table_drop': ...",
  "applied": 0,
  "statements": [{"sql": "DROP TABLE events", "params": null}]
}
```

`applied` is the number of statements that ran, so it is always 0 under
`--dry-run`. `statements` is present under `--dry-run` and carries the rendered
plan — including an empty list when the verb was refused, which is how you tell
"nothing to do" from "nothing ran".

## Backend support

Some engines have no partitioning to address, and one manages it entirely on
its own. In both cases the command reports instead of failing:

- `capability=automatic` — the engine partitions and manages storage itself.
  There is no partition DDL to name, create or target, so every verb reports
  and nothing runs.
- `capability=unsupported` — no partitioning at all; same answer.

Backends that need a server version (or an edition) before partitioning exists
answer the same way when the connected server is below it, because the
capability is read from the adapted dialect of the connection you are actually
using.

## Using these commands from an AI agent

- Run `--dry-run` first and read the report; it tells you whether the verb is
  answerable before you authorise anything.
- Branch on `state`, not on message text: `actions` means statements exist,
  anything else means the verb was not carried out.
- Pass `--yes` for destructive verbs in a non-interactive context; without it
  the run exits 5 and nothing is touched.
- Use `-o json` and read `applied` rather than counting statements in the text.
- When a verb is refused, read `report` for the `alternatives` the backend
  offers — for example an `EXCHANGE PARTITION` swap where this engine has no
  `ATTACH PARTITION` — and try that instead of forcing the refused spelling.