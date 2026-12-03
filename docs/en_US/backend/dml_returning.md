# DML Write-Back: RETURNING, Identity and Follow-Up Reads

An `INSERT` has two separate questions:

1. **Declaration** — how is the generated column declared in DDL?
2. **Read-back** — how does the write statement hand the new record or identity back?

The first is answered by `suggest_generated_value(default_type)`; the second by
`suggest_dml_returning(request)`. The dialect answers both, and the ActiveRecord
write path consumes them. They are suggestions (policy values), not capability
switches: `supports_returning_*` only says whether a statement may carry the
clause.

## The three layers

| Layer | Question | Where |
|---|---|---|
| Capability | May this statement carry `RETURNING` / `OUTPUT` / `RETURNING INTO`? | `supports_returning_insert/update/delete` and the clause-shape probes |
| DDL suggestion | How is a database-generated column declared? | `suggest_generated_value` |
| DML suggestion | How does the INSERT hand the row/identity back? | `suggest_dml_returning` |

A capability answers syntax. A suggestion answers policy. They must not
substitute for one another: a dialect may be able to spell `RETURNING` and
still choose not to use it (Snowflake has neither, for example).

## Single-row insert (`save()` on a new record)

```mermaid
flowchart TD
    A["save() on a new record"] --> B["build DMLReturningRequest"]
    B --> C{"object_kind"}
    C -->|"VIEW"| R["refuse: object is not writable"]
    C -->|"TABLE"| D["dialect.suggest_dml_returning(request)"]
    D --> E{"writable?"}
    E -->|"no"| R
    E -->|"yes"| F{"mechanism"}
    F -->|"RETURNING / OUTPUT / RETURNING_INTO"| G["request the primary-key columns; read result.data"]
    F -->|"LAST_INSERT_ID"| H["read result.last_insert_id"]
    F -->|"FOLLOW_UP"| I["execute the structured follow-up read (timing + key + consistency)"]
    F -->|"NONE"| J{"caller supplied the primary key?"}
    J -->|"yes"| K["keep the supplied key"]
    J -->|"no"| L["raise a clear error or leave the key unset"]
```

What each branch means:

- **View** — the suggestion answers `writable=False`; the write path refuses
  before issuing SQL. A model that maps a view declares
  `__object_kind__ = ObjectKind.VIEW`.
- **Immediate returning** — `RETURNING`, SQL Server `OUTPUT`, or Oracle
  `RETURNING INTO`. The write path asks the backend for the primary-key columns
  and reads the returned row from `QueryResult.data`.
- **Last insert id** — a single integer, database-generated key is available
  through `QueryResult.last_insert_id` (for example MySQL, old MariaDB, SQLite
  before 3.35, and the backend-generated integer keys in ClickHouse/BigQuery).
  Other key shapes are not eligible.
- **Follow-up** — the engine does not return the row with the write. The
  suggestion must then answer with a `FollowUpReadPlan`: timing, identifying
  key, column scope, batch scope and transaction requirement. ActiveRecord
  executes that recipe with its own query builder; the dialect never returns
  SQL text. A follow-up without a usable key is reported as `NONE`, not as an
  unexecutable promise.
- **None** — the table is writable but no mechanism can hand the new record
  back. A generated key that cannot be read is reported rather than silently
  left `NULL`.

## Update and delete

```mermaid
flowchart TD
    A["update() / delete()"] --> B["build request with operation = UPDATE / DELETE"]
    B --> C["dialect.suggest_dml_returning(request)"]
    C --> D{"mechanism"}
    D -->|"RETURNING / OUTPUT / RETURNING_INTO"| E["request returning columns; consume result.data"]
    D -->|"FOLLOW_UP (UPDATE)"| F["read after the write by the current key or write predicate"]
    D -->|"FOLLOW_UP (DELETE)"| G["read before the delete; the row disappears afterwards"]
    D -->|"NONE"| H["affected_rows only"]
```

The operation changes the follow-up timing:

- **UPDATE** uses `AFTER_WRITE`: the row still exists, and the read refreshes
  the instance from the stored values (including trigger/default changes).
- **DELETE** uses `BEFORE_WRITE`: a later SELECT cannot find the deleted row.
  The suggestion never offers an after-write read for DELETE; a backend with
  no `RETURNING`/`OUTPUT` either offers a pre-read or answers `NONE`.
- An immediate returning mechanism keeps the returned row with the statement
  itself, so UPDATE/DELETE can consume `result.data` without a second read.

## The follow-up recipe

`FOLLOW_UP` is never a bare promise. `DMLReturningSuggestion.follow_up` carries
a frozen `FollowUpReadPlan`:

| Field | Meaning |
|---|---|
| `timing` | `AFTER_WRITE` for INSERT/UPDATE; `BEFORE_WRITE` for DELETE |
| `key_source` | `PRIMARY_KEY`, `NATURAL_KEY`, or `WRITE_PREDICATE` |
| `columns` | which columns the read needs (`ANY` or `PRIMARY_KEY_ONLY`) |
| `scope` | one row; a batch repeats the same recipe per row |
| `consistency` | `SAME_TRANSACTION`, `SAME_SESSION`, or `NONE` |

The recipe is deliberately not an expression: the suggestion layer has no
table name, no key values and no SQL renderer. ActiveRecord resolves the key
from the model's own declarations and builds the SELECT with its query
builder. A `FOLLOW_UP` suggestion without a plan is rejected when the value is
constructed, and a `NON-follow-up` suggestion cannot carry one.

## Delete snapshots

`delete(keep_snapshot=True)` and `bulk_delete(records, keep_snapshot=True)` keep
a frozen `DeletedRecordSnapshot` on the instance after a successful delete. The
default `False` leaves the old return value and write path unchanged.

- Before the write, ActiveRecord reads the full mapped row with its query
  builder and opens one transaction when the backend has transactions.
- The snapshot includes every mapped column (ordinary, identity,
  generated/computed). Relations and derived fields are not columns and are
  excluded.
- All-or-nothing: if any mapped column cannot be read, the delete is refused
  with `UnsupportedFeatureError`; no partial snapshot is stored.
- It is set only when `affected_rows > 0`. A missing row or a failed delete
  leaves `deleted_snapshot = None`.
- `DeletedRecordSnapshot` is frozen: `model_name`, `primary_key`, `fields`
  (read-only mappings), and `deleted_at` (UTC, microsecond precision).
- Bulk delete stores one snapshot per record and shares one `deleted_at` for the
  batch. A partial batch does not claim snapshots for unconfirmed records.
- A later successful `save()` clears the reference; the frozen value remains
  valid if the caller kept it.

## Bulk `bulk_create()`

```mermaid
flowchart TD
    A["bulk_create(records)"] --> B["build request with bulk = true"]
    B --> C["dialect.suggest_dml_returning(request)"]
    C --> D{"scope"}
    D -->|"PER_ROW"| E["request returning columns; assign each returned row"]
    D -->|"FIRST_OF_BATCH"| F["read last_insert_id; assign first + j only under the model's contiguous-ID policy"]
    D -->|"SINGLE"| G["no per-row backfill; fall back to per-row insert or refuse"]
    D -->|"NONE"| H["no backfill; caller keys or leave keys unset"]
```

Scope is the bulk contract:

- **`PER_ROW`** — the mechanism returns one row per affected row. This covers
  `RETURNING`, SQL Server `OUTPUT`, and Oracle's per-row `RETURNING INTO` loop.
- **`FIRST_OF_BATCH`** — the mechanism reports only the first generated
  identity of a batch. The `last_insert_id + j` rule lives here; it is an
  assumption about consecutive ids, not a general guarantee.
- **`SINGLE`** — the mechanism is defined for one row, not a batch. The write
  path must not pretend that one returned row describes every record.
- **`NONE`** — no per-row backfill.

If the suggestion carries a follow-up plan, `bulk_create` runs the same recipe
for every record whose key is still unset. The batch already runs inside one
transaction, so a `SAME_TRANSACTION` recipe is satisfied without reopening one.

## Backend matrix

| Backend | DDL generated value | Single insert read-back | Bulk scope |
|---|---|---|---|
| SQLite | `INTEGER PRIMARY KEY AUTOINCREMENT` | `RETURNING` (3.35+) or `lastrowid` | `PER_ROW`; before 3.35 `FIRST_OF_BATCH` |
| MySQL | `AUTO_INCREMENT` | `last_insert_id` (single integer key only) | `FIRST_OF_BATCH` |
| MariaDB | `AUTO_INCREMENT` | `RETURNING` (10.5+ INSERT/DELETE) or `last_insert_id` | `PER_ROW` with RETURNING; otherwise `FIRST_OF_BATCH` |
| PostgreSQL | `SERIAL` / `BIGSERIAL` (sequence-backed) | `RETURNING` | `PER_ROW` |
| SQL Server | `IDENTITY` | `OUTPUT` | `PER_ROW` |
| Oracle | `IDENTITY` | `RETURNING INTO` | `PER_ROW` (backend loops per row) |
| Firebird | `IDENTITY` | `RETURNING` | `PER_ROW` (backend loops per row) |
| Snowflake | `IDENTITY` | no DML read-back; follow-up by key | `SINGLE` follow-up or `NONE` |
| ClickHouse | client snowflake id in a plain integer column | backend-generated id via `last_insert_id` | `FIRST_OF_BATCH` |
| BigQuery | client/embedded integer key | backend-generated id via `last_insert_id` | `FIRST_OF_BATCH` |
| Dummy | none (test double) | returns what the dialect composition allows | follows the same plan |

Snowflake is the important exception: it can declare an `IDENTITY` column, but
it has no DML `RETURNING`; `LAST_QUERY_ID()` plus `RESULT_SCAN` only exposes the
inserted row count. The DDL suggestion and the DML suggestion therefore do not
have to promise the same thing. A generated Snowflake key with no natural or
caller key is writable but not readable back.

## Identity, sequence and auto-increment

`suggest_generated_value` returns a `GeneratedValueSuggestion` whose `state` is:

| State | Meaning | Example |
|---|---|---|
| `generate` | Append a clause to the column | `AUTO_INCREMENT`, `AUTOINCREMENT`, `IDENTITY` |
| `embedded-in-type` | The storage type carries the mechanism | PostgreSQL `SERIAL`; ClickHouse/BigQuery plain integer |
| `unsupported` | The backend has no mechanism | an explicitly declared identity on an unsupported engine |
| `no-action` | This is not a generated key | dummy test double |

The DDL layer exposes generated-key answers through the unified
`GeneratedKeySuggestion` (`suggest_generated_key`) or, for backends that have
not adopted it, the compatibility `GeneratedValueSuggestion`
(`suggest_generated_value`); sequence, inline identity and auto-increment are
mechanisms/actions, not three separate suggestions. With the unified answer the
caller can state a preference (`ANY` by default) and request options
(`generation`, `start`, `increment`, range, `cycle`); a preference the dialect
cannot express is reported as `UNSUPPORTED` with `alternatives`, never silently
replaced. See [Backend Suggestions](suggestions.md#the-generated-key-question).
The DML side consumes the *fact* they establish — whether the value is
database-generated — and chooses a read-back route:

| DDL declaration | DDL suggestion | Typical single-row DML answer |
|---|---|---|
| MySQL/MariaDB `AUTO_INCREMENT` | `generate` + auto-increment clause | `LAST_INSERT_ID` (single integer key); `RETURNING` on MariaDB 10.5+ |
| SQLite `INTEGER PRIMARY KEY AUTOINCREMENT` | `generate` + SQLite clause | `RETURNING` (3.35+) else `LAST_INSERT_ID` (`lastrowid`) |
| PostgreSQL `SERIAL` / `BIGSERIAL` (sequence-backed) | `embedded-in-type` | `RETURNING` |
| SQL Server / Oracle / Firebird / Snowflake `IDENTITY` | `generate` + `IdentityClause` | `OUTPUT` / `RETURNING INTO` / `RETURNING`; Snowflake `FOLLOW_UP` or `NONE` |
| ClickHouse / BigQuery plain integer filled by the backend | `embedded-in-type` | `LAST_INSERT_ID` (backend-generated id) |
| Explicit `CREATE SEQUENCE` + `NEXTVAL` default | `suggest_generated_key` answers `SEQUENCE` with a plan where the backend adopts it; the compatibility value has no separate state | `RETURNING` / `RETURNING INTO`; a caller-side `seq.NEXTVAL` pre-fetch is the alternative |
| No generated value (UUID, caller key, test double) | `no-action` / `unsupported` | no read-back needed; `caller_key=True` or `NONE` |

The declaration and the read-back meet at the INSERT:

- `generate` / `embedded-in-type` means the database (or the backend on its
  behalf) supplies the value. The DML suggestion chooses an immediate
  mechanism, a scalar `last_insert_id`, a follow-up read, or `NONE`.
- A sequence-backed default (PostgreSQL `SERIAL`, Oracle/Firebird sequences)
  can be returned by `RETURNING` / `RETURNING INTO`; a pre-fetch
  `seq.NEXTVAL` is a caller-side alternative.
- A client-generated UUID is known before the insert; the DML suggestion does
  not need to return it, and `caller_key` is true.
- `unsupported` / `no-action` means no generated value; the DML suggestion must
  not claim an identity mechanism.

## Failure modes

- **View** — `writable=False`; the write is refused.
- **Bulk `SINGLE`** — one-row mechanism is not a per-row contract; use a
  per-row insert or require explicit keys.
- **`FOLLOW_UP` without a key** — cannot identify the row; the suggestion
  returns `NONE`.
- **`LAST_INSERT_ID` with a composite/string key** — not eligible; the suggestion
  does not choose it.
- **Generated key with no read-back** — the write succeeds only if the caller
  supplied the key; otherwise the key remains unknown and the write path
  reports it.

The shared contract lives in the testsuite under
`feature/basic/dml/test_dml_returning_suggestion_contract.py`; each backend
re-exports it. The DDL answer, the INSERT and the read-back plan are checked
together by `feature/suggestions/test_generated_key_lifecycle.py` — see
[Backend Suggestions](suggestions.md#the-generated-key-question).
