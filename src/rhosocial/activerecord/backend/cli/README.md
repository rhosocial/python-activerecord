# `explain` — shared backend CLI contract

Every backend CLI that supports EXPLAIN exposes the same `explain` command.
The command, input modes, validation, rendering and exit codes live in this
package; a backend supplies only connection flags and backend factories.

```bash
rhosocial-activerecord-<backend> explain [OPTIONS] [SQL]
```

## Inputs

Exactly one source is used:

- a SQL positional argument;
- `--file PATH`;
- stdin when neither is given;
- `--named-query MODULE.CALLABLE` (never combined with SQL or `--file`).

Named-query parameters use `--param KEY=VALUE`; values that are valid JSON
literals become numbers, booleans, `null`, arrays or objects. Other values
remain strings.

## What is accepted

- Raw SQL is wrapped in `RawSQL`.
- A named query must resolve to an `Executable` expression.
- Named queries may be `DQL`, `SELECT` or `DML`.
- An EXPLAIN statement is refused, whether in raw SQL or returned by a named
  query; the inner statement is the input.
- Multiple SQL statements are refused. A trailing semicolon is allowed.
- DDL, COPY and transaction statements are refused for named queries; the
  server decides for raw SQL.

## `--analyze`

`--analyze` executes the statement. DML requires `--force`, including a
data-modifying CTE such as `WITH ... UPDATE`. A backend that cannot produce an
actual plan refuses the option by name.

## Output

`-o table|json|csv|tsv` selects CLI serialization. `--plan-format` selects the
engine's plan spelling (`text`, `json`, `xml`, `yaml`, `tree`, `traditional`);
unsupported values are refused by the dialect, not silently dropped.

Typical fields:

- `--dry-run` prints the generated EXPLAIN SQL and parameters; nothing runs.
- `--verbose`, `--costs`, `--buffers`, `--timing`, `--settings`, `--wal` are
  engine options; each backend refuses words its grammar does not have.

## Exit codes

| Code | Meaning |
| :--- | :--- |
| `0` | The plan or refusal-free answer was produced. |
| `1` | An option or capability is not available here. |
| `4` | Usage or validation error. |
| `5` | Connection or execution failure. |

## Backend adapter

A backend implements `ExplainCliAdapter`:

- `add_connection_args(parser)`
- `open_sync_backend(args)`
- `open_async_backend(args)`

Two optional hooks cover engines whose EXPLAIN is not one SQL statement:

- `execute_sync(backend, expression, options)` and its async twin return the
  backend's `QueryResult`; the default path renders one `ExplainStatement` and
  executes it. Oracle uses this shape to read `PLAN_TABLE`.
- `async_supported = False` plus `async_unavailable_message` makes `--async`
  refuse with exit code `1` before a backend is constructed. ClickHouse uses
  this because `clickhouse-connect` is synchronous-only.
