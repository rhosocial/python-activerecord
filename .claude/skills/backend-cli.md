# SQLite backend CLI

> Scope: the `backend-suggestions` worktree of `python-activerecord` (the SQLite backend ships with
> the core library). This is a **database tool** (run SQL, explain, introspect, status, named
> objects); it knows nothing about ActiveRecord models. Use the core CLI for model-level DML/DQL.
> Every command below was actually run with `--help` on this machine (see verification status).

## Entry point and invocation

- Module: `python -m rhosocial.activerecord.backend.impl.sqlite`
- Console script: `rhosocial-activerecord-sqlite` (equivalent once installed)
- Driver: the standard library `sqlite3`, nothing to install. Without `--db-file` the CLI uses an
  in-memory database.
- In the worktree: `PYTHONPATH=<core worktree>/src` (no other backend needed).

## Global options

Only `-h/--help` exists at top level. Connection options go after the subcommand; every subcommand
offers `--async`.

## Subcommands

| Subcommand | Purpose | Required arguments | Common options | Example |
|---|---|---|---|---|
| `info` | Backend identity, capabilities, protocols, partition, suggestions | none | `[SECTION ...]`, `--all`, `-v/-vv`, `--version` | `... info capabilities -v` |
| `query` | Execute SQL | SQL or `-f FILE` | `-o`, `-f/--file`, `--executescript`, `--async` | `... query --db-file my.db "SELECT 1"` |
| `explain` | Explain one statement or named query | SQL or `-f` / `--named-query` | `--analyze --verbose --buffers --timing`, `--plan-format`, `--dry-run`, `--param K=V` | `... explain --db-file my.db "SELECT * FROM t"` |
| `introspect` | Database/object introspection (10 types) | type | `--include-system`, `--column`, `--right-table`, `--right-column` | `... introspect tables --db-file my.db` |
| `status` | Server status overview | none | `{all,config,performance,storage,databases}`, `-v` | `... status config --db-file my.db` |
| `named-expression` | Run a named expression | `qualified_name` | `--param`, `--describe`, `--dry-run`, `--list`, `--explain`, `--force` | `... named-expression app.q.high_value --param threshold=10` |
| `named-procedure` | Run a named procedure | `qualified_name` | `--param`, `--transaction {auto,step,none}`, `--describe`, `--dry-run`, `--list` | `... named-procedure app.p.monthly --param month=2026-03` |
| `named-procedure-graph` | Run a procedure graph | `qualified_name` | `--params JSON`, `--describe`, `--validate`, `--waves`, `--trace`, `--format` | `... named-procedure-graph app.npg.report --describe` |
| `named-migration` | Run a named migration UP/DOWN | `qualified_name` | `--direction`, `--record-store`, `--dry-run`, `--describe`, `--list`, `--param`, `--all`, `--single-transaction` | `... named-migration app.m.v001 --direction up` |
| `named-connection` | Manage named connections | none (option-driven) | `--list`, `--show NAME`, `--describe NAME`, `--param` | `... named-connection --list app.connections` |

`introspect` types: tables, views, columns, indexes, foreign-keys, triggers, database,
column-profiles, value-samples, join-coverage. This backend has **no** `partition` subcommand.

## Connection arguments

1. **Database file**: `--db-file PATH` (highest priority; overrides the database of a named
   connection). Omit it to use an in-memory database.
2. **Named connection**: `--named-connection myapp.connections.prod_db` (dotted path; the core CLI
   uses `module:callable`), then `--conn-param KEY=VALUE` (repeatable) to override fields.
3. `--async` selects the asynchronous backend.

`--backend-class`, `--config-class`, `--config` and `--path` are core CLI options, not backend CLI
options.

## Output formats and exit codes

- Common `-o/--output {table,json,csv,tsv}`, default `table`.
- `info` only supports `{table,json}`; `named-procedure-graph` also has
  `--format {json,table,text}`.
- Exit codes: `0` success; `2` argparse usage error. The no-subcommand and database error codes are
  not documented in the help and were not measured.

## Common tasks

```powershell
$env:PYTHONPATH = '<core worktree>\src'
$py = '<any usable venv>\Scripts\python.exe'

# Connection check / create a database
& $py -m rhosocial.activerecord.backend.impl.sqlite info connection
& $py -m rhosocial.activerecord.backend.impl.sqlite query --db-file my.db "CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)"
& $py -m rhosocial.activerecord.backend.impl.sqlite query --db-file my.db "INSERT INTO t (name) VALUES ('a')"
& $py -m rhosocial.activerecord.backend.impl.sqlite query --db-file my.db "SELECT * FROM t" -o json

# Multi-statement script
& $py -m rhosocial.activerecord.backend.impl.sqlite query --db-file my.db --executescript -f script.sql

# Explain
& $py -m rhosocial.activerecord.backend.impl.sqlite explain --db-file my.db "SELECT * FROM t WHERE id = 1"
& $py -m rhosocial.activerecord.backend.impl.sqlite explain --dry-run "SELECT 1"

# Introspection
& $py -m rhosocial.activerecord.backend.impl.sqlite introspect tables --db-file my.db -o json
& $py -m rhosocial.activerecord.backend.impl.sqlite introspect columns t --db-file my.db

# Status
& $py -m rhosocial.activerecord.backend.impl.sqlite status all --db-file my.db

# Migration
& $py -m rhosocial.activerecord.backend.impl.sqlite named-migration app.migrations.v001 --db-file my.db --direction up --record-store ./migrations.json
& $py -m rhosocial.activerecord.backend.impl.sqlite named-migration app.migrations --all --db-file my.db --record-store ./migrations.json --dry-run
```

## Local verification status

- **Actually run**: top-level `--help`; `--help` for every first-level subcommand (info, query,
  explain, introspect, status, named-expression, named-procedure, named-procedure-graph,
  named-migration, named-connection).
- **Interpreter**: `python-activerecord-mysql/.venv3.13` (borrowed; stdlib sqlite3 available); core
  code from `python-activerecord/.worktree/backend-suggestions`.
- **Not verified**: real execution (only help was run); the no-subcommand exit code was not
  measured.

## See also

- Core CLI (model level: dml/dql/set/cte/migrate): `python-activerecord/.claude/skills/backend-cli.md`
- Example scripts: `src/.../backend/impl/sqlite/examples/cli/`
