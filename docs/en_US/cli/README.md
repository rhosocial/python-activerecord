# Model Command-Line Interface

`rhosocial-activerecord` is the **model** entry point. It is not the same
command as `rhosocial-activerecord-<backend>` (for example
`rhosocial-activerecord-sqlite`): the backend command executes SQL and
introspects the database, while this command operates on ActiveRecord model
classes through the framework APIs.

The CLI is a thin adapter. It never builds SQL strings: DML calls ActiveRecord
methods, DQL calls `ActiveQuery`, and `set` / `cte` execute user-supplied
`SetOperationQuery` / `CTEQuery` objects.

> 💡 **Note**: Model commands run through the model's configured backend: the CLI calls
> ActiveRecord APIs, and those APIs execute SQL through the backend. A fresh model defaults
> to the built-in `DummyBackend`, which can only build SQL and cannot execute `save()` /
> `find()` / `all()`. Before running commands that touch the database, configure a real
> backend (SQLite in these docs) via `--backend-class` / `--config-class` (see
> [Connections](connections.md)) or have the model module call `configure()`.

> 💡 **AI Prompt:** "My model CLI command reports 'No backend configured' because the model still uses the default DummyBackend. How do I connect it to SQLite so the command executes?"

## Pages

| Page | Contents |
|------|----------|
| [DML](dml.md) | `dml create/update/delete`, dry runs, soft delete, read-only models |
| [Bulk DML](bulk.md) | `dml bulk create/update/delete`, JSON and JSONL input, batching |
| [DQL](dql.md) | `dql get/list/count/exists/aggregate/run`, filters, pagination, aggregates |
| [Set operations and CTEs](set-cte.md) | `set union/union-all/intersect/except`, `set run`, `cte run` |
| [Partition maintenance](partition.md) | `partition build/add/drop/split/merge/retention/table_alter/table_drop` |
| [Connections](connections.md) | Model references, backend/config classes, named connections, async models |
| [Output and pipes](output.md) | Formats, fields, pipes, logging, exit codes |
| [Errors](errors.md) | Exception mapping, validation semantics, cancellation |

Runnable examples live in
[`docs/examples/chapter_13_cli`](../../examples/chapter_13_cli/README.md).

## Installation

The CLI ships with the core package. `table` output needs the optional `[cli]`
extra:

```bash
pip install "rhosocial-activerecord[cli]"
```

Without `rich`, `-o table` falls back to JSON instead of failing.

## Command tree

```text
rhosocial-activerecord
├── dml
│   ├── create
│   ├── update
│   ├── delete
│   └── bulk
│       ├── create
│       ├── update
│       └── delete
├── dql
│   ├── get
│   ├── list
│   ├── count
│   ├── exists
│   ├── aggregate
│   └── run
├── set
│   ├── union
│   ├── union-all
│   ├── intersect
│   ├── except
│   └── run
├── cte
│   └── run
└── partition
    ├── build
    ├── add
    ├── drop
    ├── split
    ├── merge
    ├── retention
    ├── table_alter
    └── table_drop
```

## Feature summary

| Command | Purpose | Main options | Typical output |
|---------|---------|--------------|----------------|
| `dml create` | Insert one record | `--data` | the created record |
| `dml update` | Update one record by primary key | `--pk`, `--data` | the updated record |
| `dml delete` | Delete one record | `--pk`, `--yes`, `--dry-run` | `action`, `pk`, `affected` |
| `dml bulk create` | Insert many records | `--data`, `--input-format`, `--batch-size` | created records |
| `dml bulk update` | Update many records | `--data`, `--update-fields`, `--batch-size` | `action`, `affected` |
| `dml bulk delete` | Delete many records by primary key | `--data`, `--yes`, `--dry-run` | `action`, `affected` |
| `dql get` | Fetch one record by primary key | `--pk` | one record |
| `dql list` | Filter, sort, and page records | `--where`, `--order-by`, `--select`, pagination | records |
| `dql count` | Count matching records | `--where` | scalar |
| `dql exists` | Test whether any record matches | `--where` | scalar |
| `dql aggregate` | Scalar or grouped aggregate | `--fn`, `--field`, `--group-by`, `--distinct` | scalar or rows |
| `dql run` | Execute a user-supplied `ActiveQuery` | `--query`, `--mode` | depends on `--mode` |
| `set union` etc. | Combine two model queries | `--left-model`, `--right-model`, `--left-where`, `--right-where` | rows |
| `set run` | Execute a user-supplied `SetOperationQuery` | `--query` | rows |
| `cte run` | Execute a user-supplied `CTEQuery` | `--query` | rows |
| `partition build` | Declare a partitioned table at CREATE time | `--strategy`, `--table`, `--key`, `--definition`, `--dry-run` | the plan, and its statements under `--dry-run` |
| `partition add` | Add a partition | `--strategy`, `--table`, `--definition`, `--name` | the plan, and its statements under `--dry-run` |
| `partition drop` | Drop partitions | `--strategy`, `--table`, `--name`, `--yes`, `--dry-run` | the plan, and its statements under `--dry-run` |
| `partition split` | Split one partition into replacements | `--strategy`, `--table`, `--source`, `--target`, `--yes` | the plan, and its statements under `--dry-run` |
| `partition merge` | Merge adjacent partitions | `--strategy`, `--table`, `--source`, `--target`, `--yes` | the plan, and its statements under `--dry-run` |
| `partition retention` | Retire partitions older than a cutoff | `--strategy`, `--table`, `--cutoff`, `--yes` | the plan, and its statements under `--dry-run` |
| `partition table_alter` | Change the table's partitioning scheme | `--strategy`, `--table`, `--mode`, `--count`, `--yes` | the plan, and its statements under `--dry-run` |
| `partition table_drop` | Drop the whole partitioned table | `--strategy`, `--table`, `--yes`, `--dry-run` | the plan, and its statements under `--dry-run` |

Rules that apply to every command:

- stdout carries data only; notes, logs, and errors go to stderr.
- `-o` defaults to `table` on a TTY and `json` otherwise.
- Exit codes are stable; see [Output and pipes](output.md#exit-codes).
- Destructive commands never prompt in a non-interactive context; they fail
  with exit code 5 unless `--yes` is given.
- A partition verb the backend refuses is a report, not a failure: exit 0,
  nothing applied, and the `alternatives` the backend offered are printed.

## Quick start

```bash
# One record
rhosocial-activerecord dml create \
  --model app.models:User \
  --backend-class mypkg.backend:MyBackend \
  --config-class mypkg.config:MyConnectionConfig \
  --config database=app.db \
  --data '{"name": "Alice", "age": 30}' -o json

# Filtered list
rhosocial-activerecord dql list \
  --model app.models:User \
  --where "status=active" --order-by "created_at desc" --limit 20 -o json

# Count as a bare value
rhosocial-activerecord dql count --model app.models:User -o value
```

The connection flags are only needed when the model module does not call
`configure()` itself. See [Connections](connections.md).

## Using these commands from an AI agent

- Prefer `-o json` or `-o jsonl`: the payload is parseable and never mixed with
  log lines.
- Always pass `--yes` to destructive commands; prompts would block the agent.
- Branch on exit codes, not on message text. The codes are stable; messages are
  meant for humans.
- Prefer `dql run` with a small Python query factory when `--where` is not
  expressive enough: it avoids shell-quoting complex predicates.
- Read the per-page "Using these commands from an AI agent" section for
  command-specific advice.
