# Table Reshape Across Backends

A structural rewrite that in-place ALTER cannot express, or a table split or
merge, is planned by three suggestion protocols: reshape, swap and copy. The
backend answers each decision with values; the ActiveRecord layer owns the
phases and executes them. This page records what each backend publishes, not the
private spelling behind it.

## Answer matrix

| Backend | Route | Swap | Copy | Partition target | Native rebuild |
|---|---|---|---|---|---|
| MySQL | shadow | `atomic_multi_rename` | `insert_select` | `partition_exchange` | refused |
| MariaDB | shadow | `atomic_multi_rename` | `insert_select` | `partition_exchange` | refused |
| PostgreSQL | shadow | `transactional_renames` | `insert_select` | `partition_attach` | limited, declaration-driven |
| Oracle | shadow | `sequential_window` | `insert_select` | `partition_exchange` | refused |
| SQL Server | shadow | `sequential_window` | `insert_select` | switch | refused |
| Snowflake | shadow | `swap_with` (replace), rename (new name) | `insert_select` | none | refused |
| ClickHouse | shadow | atomic rename (new name), sequential window (replace) | `insert_select` | `partition_attach` | limited `MODIFY COLUMN` |
| Firebird | refused | `unsupported` | `insert_select` only | none | refused |
| BigQuery | shadow | atomic rename (new name), sequential window (replace) | `insert_select` | none | refused |
| SQLite | shadow | `transactional_renames` | `insert_select` | none | not applicable |

Every backend answers split and merge through the same reshape protocol: one
staging table and copy per target (split), or one copy per source into one
staging table (merge), with swaps per target. A shadow swap needs a table
rename; Firebird has none, so its reshape is an explicit refusal even though its
copy route is usable.

## What the answer carries

A valued reshape answer carries `swaps` and `copies` tuples. A `NATIVE` route
instead carries an actionable `NativeRebuildPlan`. A refusal is empty, states a
reason, and points at a `ChangePointFallback`. A step reported without its
statement is not executable and is never accepted as complete.

The staged table is declared by the caller as a full `CreateTableStatement`, so
its columns, keys, constraints and partition survive the rename. A backend that
can carry the old structure forward may accept an absent declaration (for
example `CREATE TABLE ... LIKE`); one that cannot refuses and asks for the
declaration.

`insert_select` copies are built by the ActiveRecord layer as generic DML
batches from the backend's `chunk_key` and batch limit. Exchange, attach,
switch and native copies carry their own statements. Online copy is refused
unless a backend publishes a real change-capture route; none does.

## Swap forms

A replace swaps an existing table with its staging successor and keeps a
backup; a split branch or merged target makes a new staging table visible under
a new name with no backup. The answer reports `atomic`, the window and the
rollback statements. A sequential window means the old name is briefly absent;
it is never reported as atomic.

## Refusals common to the family

- online copy or reshape
- named dependents with no rebuild statements (`DependentsPolicy.BLOCK`)
- a declaration that is not an executable `CreateTableStatement`
- split/merge without its rules
- no derivable chunk key for `INSERT ... SELECT`
- a target partition where the backend has no exchange/attach form
- search indexes, inline indexes or constraints the engine cannot recreate

Per-backend details and exact SQL live in each backend's suggestion tests. The
shared contract runs the same reshape, swap and copy requests on every dialect
and accepts only a complete payload or an explicit refusal.
