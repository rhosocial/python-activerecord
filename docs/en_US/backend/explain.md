# Query Explain Interface

The `explain()` interface provides a structured way to execute `EXPLAIN` statements against a database backend and receive typed, backend-specific result objects. It is designed for query analysis, performance debugging, and index-usage verification.

## Overview

The explain system is accessible directly via `backend.explain(expression, options)` and provides:

- **Bytecode Analysis** (SQLite): Inspect the virtual machine program SQLite compiles for a query
- **Query Plan Analysis**: Obtain a human-readable description of the query strategy
- **Index Usage Detection**: Automatically determine whether a query performs a full scan, uses an index with table lookup, or benefits from a covering index
- **Typed Results**: Backend-specific `pydantic.BaseModel` result objects rather than raw dictionaries
- **Sync and Async Parity**: Identical API shapes for synchronous and asynchronous backends

## Architecture Design

### Module Structure

```
backend/explain/
├── __init__.py          # Module exports
├── types.py             # BaseExplainResult base class
├── protocols.py         # Sync and async protocol definitions
└── backend_mixin.py     # SyncExplainBackendMixin / AsyncExplainBackendMixin

backend/impl/sqlite/explain/
├── __init__.py          # SQLite explain exports
└── types.py             # SQLite-specific result row and result classes
```

### Sync and Async Separation

The explain system follows the project's sync/async parity principle. Protocols and mixins are strictly separated:

| Class | Role |
|-------|------|
| `SyncExplainBackendProtocol` | Runtime-checkable protocol for synchronous backends |
| `AsyncExplainBackendProtocol` | Runtime-checkable protocol for asynchronous backends |
| `SyncExplainBackendMixin` | Mixin that implements sync `explain()` via `fetch_all()` |
| `AsyncExplainBackendMixin` | Mixin that implements async `explain()` via `await fetch_all()` |
| `_ExplainMixinBase` | Shared non-I/O logic: SQL building and the `_parse_explain_result()` hook |

### Result Base Class

All explain results inherit from `BaseExplainResult`, a plain `pydantic.BaseModel` (not an `ActiveRecord`):

```python
from rhosocial.activerecord.backend.explain.types import BaseExplainResult

# The model fields every explain result carries
for name, field in BaseExplainResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

Using `pydantic.BaseModel` avoids a reverse dependency from the backend layer back to the ActiveRecord model layer.

## Basic Usage

### Explaining a Query (Sync)

```python
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainResult
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, IntegerColumn, NamedRelationRef, QueryStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

dialect = SQLiteDialect()
backend = SQLiteBackend(database=":memory:")
backend.connect()
backend.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")

# Explain the bytecode for a typed query
expr = QueryStatement(
    dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=(IntegerColumn(dialect, "id") == 1),
)
result = backend.explain(expr)

assert isinstance(result, SQLiteExplainResult)
print(f"SQL:      {result.sql}")
print(f"Duration: {result.duration * 1000:.2f} ms")
for row in result.rows:
    print(f"  {row.addr:>4}  {row.opcode:<18}  {row.p1:>4}  {row.p2:>4}  {row.comment or ''}")
```

### Using the Expression Builder

You can pass any `BaseExpression` (except `ExplainStatement` itself, which
`explain()` builds around the expression for you):

```python
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, NamedRelationRef, QueryStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table

query = QueryStatement(
    dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
)
result = backend.explain(query)
```

### EXPLAIN QUERY PLAN

Pass `ExplainOptions(type=ExplainType.QUERY_PLAN)` to obtain the query strategy instead of bytecode:

```python
from rhosocial.activerecord.backend.expression.statements import (
    ExplainOptions, ExplainType,
)
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainQueryPlanResult

opts = ExplainOptions(type=ExplainType.QUERY_PLAN)
result = backend.explain(query, opts)

assert isinstance(result, SQLiteExplainQueryPlanResult)
for row in result.rows:
    print(f"  {row.detail}")
```

### Async API

```python
import asyncio

from rhosocial.activerecord.backend.impl.sqlite.backend import AsyncSQLiteBackend

async_backend = AsyncSQLiteBackend(database=":memory:")


async def main():
    await async_backend.connect()
    await async_backend.execute(
        "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)"
    )

    result = await async_backend.explain(query)        # bytecode
    result = await async_backend.explain(query, opts)  # query plan
    await async_backend.disconnect()


asyncio.run(main())
```

## SQLite Result Types

SQLite provides two completely different output schemas depending on the EXPLAIN mode. The backend returns a dedicated typed object for each.

### SQLiteExplainResult (Bytecode)

Returned for plain `EXPLAIN <stmt>`. Each row represents one VDBE (Virtual DataBase Engine) instruction:

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainRow

# addr: program counter address;  opcode: instruction name
# p1: first operand (often cursor number)
# p2: second operand (often B-tree page number or jump target)
# p3: third operand;  p4: optional string or blob operand
# p5: flags bitmask;  comment: human-readable annotation
for name, field in SQLiteExplainRow.model_fields.items():
    print(f"{name}: {field.annotation}")
```

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainResult

for name, field in SQLiteExplainResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

#### Understanding Bytecode Opcodes

The most important opcodes for query analysis:

| Opcode | Meaning |
|--------|---------|
| `OpenRead` | Opens a cursor on a B-tree (table or index) for reading |
| `OpenWrite` | Opens a cursor on a B-tree for writing; an UPDATE still reads through it |
| `Rewind` / `Last` | Moves cursor to the first / last row (beginning of a full scan) |
| `Next` / `Prev` | Advances the cursor one row |
| `SeekRowid` | Positions a *table* cursor on a rowid (equality) |
| `SeekGE` / `SeekGT` / `SeekLE` / `SeekLT` / `SeekEQ` | Positions a cursor on a key (an index seek, or a rowid range on a table cursor) |
| `Count` | Reads a B-tree's entry count directly (`COUNT(*)` over a table or a covering index) |
| `DeferredSeek` | Defers moving the table cursor until a column is actually needed |
| `IdxRowid` | Reads the rowid from the current index cursor |
| `Column` | Reads a column value from a cursor |
| `OpenAutoindex` | Builds the planner's transient index; not a persistent index cursor |

The P4 operand is what says *which B-tree* a cursor is on, and P5 is only a
flags operand:

| Cursor | P4 | Example |
|--------|----|---------|
| Table (rowid B-tree) | The table's field count, or absent (older output) | `'4'`, `NULL` |
| Index B-tree | The index's `KeyInfo` record, starting with `k(` | `'k(2,,)'` |

P5 cannot stand in for P4: a `DISTINCT` index scan opens the index with
`P5=0`, while an `UPDATE` opens the table for writing with `P5=8`.

### SQLiteExplainQueryPlanResult (Query Plan)

Returned for `EXPLAIN QUERY PLAN <stmt>`. Each row describes one step in the query strategy:

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainQueryPlanRow

# id: row identifier (used to build the tree structure)
# parent: parent row id (0 = top-level)
# notused: reserved field (always 0 in current SQLite)
# detail: human-readable description of the step
for name, field in SQLiteExplainQueryPlanRow.model_fields.items():
    print(f"{name}: {field.annotation}")
```

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import (
    SQLiteExplainQueryPlanResult,
)

for name, field in SQLiteExplainQueryPlanResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

The `detail` text uses keywords such as `SCAN`, `SEARCH`, and `USING (COVERING) INDEX` that directly indicate the query strategy.

## Index Usage Analysis

Both `SQLiteExplainResult` and `SQLiteExplainQueryPlanResult` provide built-in helpers for detecting whether a query uses an index.

### `analyze_index_usage()`

Returns an `IndexUsage` member — the shared enum from
`rhosocial.activerecord.backend.explain`, classified per plan step. Its
string value is one of four labels:

| Label | Meaning |
|-------|---------|
| `IndexUsage.FULL_SCAN` (`"full_scan"`) | No index used; all rows are examined |
| `IndexUsage.INDEX_WITH_LOOKUP` (`"index_with_lookup"`) | Index used to locate rows, but the table is still accessed for non-index columns |
| `IndexUsage.COVERING_INDEX` (`"covering_index"`) | A covering index satisfies the query without any table access |
| `IndexUsage.UNKNOWN` (`"unknown"`) | The evidence does not settle the question: an empty plan, a rowid/primary-key access (not a secondary index), or a plan element this classifier cannot read |

Because `IndexUsage` inherits from `str`, comparisons against the historical
string labels keep working.

### Convenience Properties

| Property | Type | Description |
|----------|------|-------------|
| `is_full_scan` | `bool` | `True` when no index is used |
| `is_index_used` | `bool` | `True` when any index is used |
| `is_covering_index` | `bool` | `True` when a covering index eliminates table access |

### Example: Diagnosing Index Usage

```python
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, Column, IntegerColumn, NamedRelationRef, QueryStatement,
    StringColumn,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ExplainOptions, ExplainType,
)

backend.execute(
    "CREATE TABLE IF NOT EXISTS orders "
    "(id INTEGER PRIMARY KEY, status TEXT, total REAL)"
)
backend.execute("CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status)")
backend.execute(
    "CREATE TABLE IF NOT EXISTS order_items "
    "(id INTEGER PRIMARY KEY, order_id INTEGER, sku TEXT)"
)
backend.execute(
    "CREATE INDEX IF NOT EXISTS idx_order_items_order_sku "
    "ON order_items (order_id, sku)"
)

queries = {
    "full scan": QueryStatement(
        dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
    ),
    "index lookup": QueryStatement(
        dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        where=(StringColumn(dialect, "status") == "pending"),
    ),
    "covering index": QueryStatement(
        dialect,
        select=[Column(dialect, "sku")],
        from_=NamedRelationRef(dialect, Table(dialect, "order_items")),
        where=(IntegerColumn(dialect, "order_id") == 1),
    ),
}

for label, query in queries.items():
    # Bytecode analysis
    result = backend.explain(query)
    print(f"{label}: {result.analyze_index_usage()}")
    print(f"  is_full_scan={result.is_full_scan}, "
          f"is_index_used={result.is_index_used}, "
          f"is_covering_index={result.is_covering_index}")

    # Query plan analysis (same properties available)
    plan = backend.explain(
        query,
        ExplainOptions(type=ExplainType.QUERY_PLAN),
    )
    for row in plan.rows:
        print(f"  plan: {row.detail}")
```

#### How the Bytecode Verdict Is Reached

The classifier reads the program as **cursors**, not as a count of `OpenRead`
rows. It asks what each cursor is on (`OpenRead`/`OpenWrite` + P4), whether the
program navigates it (a seek or `Rewind`/`Next` naming its P1), and whether a
table is read end to end.

Rules, in precedence order:

1. **No cursor rows** — `UNKNOWN`. An empty program, or a plan that only writes
   rows (a plain `INSERT`), carries no evidence; absence of a scan is not a scan.
2. **A fully scanned table** — `FULL_SCAN`. A table cursor is scanned when it is
   stepped without being seeked, or when `Count` reads its entry count. This
   outranks an index access elsewhere, because the verdict answers whether the
   plan avoids full scans at all.
3. **An unrecognised cursor** (P4 is neither `k(...)` nor the field count) —
   `UNKNOWN`.
4. **Index access, no table cursor** — `COVERING_INDEX`. A full index scan
   (`DISTINCT` / `ORDER BY` over the index) counts here: no table cursor at all.
5. **Index access, table cursor present** — `INDEX_WITH_LOOKUP`.
6. **Anything else** — `UNKNOWN`: a rowid access, or a write-only plan.

An index cursor opened by `OpenWrite` counts as index *access* only when the
program seeks or steps it. An index opened merely to record a changed row
(`IdxInsert`) is written, not read, so `UPDATE t SET c = 1` over a table with an
index stays a full scan instead of claiming an index lookup.

**Rowid access is not a secondary index.** `SeekRowid` (equality) and
`SeekGE`/`SeekGT` (range) on a *table* cursor position the table's own rowid
B-tree. That B-tree is the table, so the verdict is `UNKNOWN` — never
`COVERING_INDEX` and never `INDEX_WITH_LOOKUP`:

```
OpenRead   p1=0  p2=<table root>  p4='4'   # table cursor
SeekRowid  p1=0  ...                        # rowid equality: not an index
```

**Patterns:**

```
# Full scan: the table cursor is stepped without a seek
OpenRead  p1=0  p2=<table root>  p4='4'
Rewind    p1=0
Next      p1=0

# Index with table lookup: an index cursor is seeked, a table cursor is open
OpenRead  p1=0  p2=<table root>  p4='4'
OpenRead  p1=1  p2=<index root>  p4='k(2,,)'
SeekGE    p1=1  ...
Next      p1=1
DeferredSeek p1=1
Column    p1=0  ...             # the table read that makes this a lookup

# Covering: only an index cursor is opened (here a DISTINCT index scan)
OpenRead  p1=2  p2=<index root>  p4='k(2,,)'  p5=0
Rewind    p1=2
Next      p1=2
```

**Limits.** Cursor numbers are matched across the whole program. `OpenAutoindex`
is the planner's transient index and is not a cursor open the classifier reads,
so an automatic-index plan is classified by its persistent cursors only. A
`WITHOUT ROWID` table's primary-key B-tree *is* an index B-tree, and bytecode
cannot tell it from a secondary index; the query-plan text can (see below).

#### How the Query-Plan Verdict Is Reached

Each `SCAN`/`SEARCH` row is read per relation:

| Detail row | Access |
|---|---|
| `SEARCH <rel> USING COVERING INDEX <idx>` / `SCAN <rel> USING COVERING INDEX <idx>` | covering |
| `SEARCH <rel> USING INDEX <idx>` / `SCAN <rel> USING INDEX <idx>` | lookup (a search, or a full index scan plus table reads) |
| `SCAN <rel>` (no `USING` clause) | full scan |
| `SEARCH <rel> USING INTEGER PRIMARY KEY (...)` | **no secondary index** (rowid) |
| `SEARCH <rel> USING PRIMARY KEY (...)` | **no secondary index** (`WITHOUT ROWID` PK B-tree, which is the table's storage) |
| `USING AUTOMATIC COVERING INDEX` / `USING AUTOMATIC INDEX` | covering / lookup of a **transient** planner-made index |
| `VIRTUAL TABLE INDEX ...`, `(UNINDEXED)` | unclassified (not a B-tree index access) |

Every other row is structural and decides nothing: `MULTI-INDEX OR` and its
`INDEX 1`/`INDEX 2` children (the `SEARCH` rows beneath them carry the access),
`SCALAR SUBQUERY`, `LIST SUBQUERY`, `CORRELATED SCALAR SUBQUERY`, `COMPOUND
QUERY`, `LEFT-MOST SUBQUERY`, `MATERIALIZE`, `CO-ROUTINE`, `BLOOM FILTER ON ...`,
and `USE TEMP B-TREE FOR ORDER BY` / `FOR GROUP BY` / `FOR DISTINCT` — a
temporary sort B-tree is not index access.

Verdict precedence, per relation and then across relations:

1. any relation fully scanned → `FULL_SCAN`;
2. otherwise any relation read with a lookup → `INDEX_WITH_LOOKUP`;
3. otherwise, when every relation is covering → `COVERING_INDEX`;
4. otherwise → `UNKNOWN`.

A single covering row no longer decides a join or a subquery plan — the outer
`SCAN` does. An unclassified access does not outrank a classified one on the
same relation, so a `MULTI-INDEX OR` plan that seeks a secondary index for one
branch and the rowid for another is still `INDEX_WITH_LOOKUP`.

**Automatic indexes** are marked transient on purpose: `AUTOMATIC COVERING
INDEX` means the planner built an index for *this* execution. The verdict
describes that access path, not the schema — no index exists for the caller to
reuse, add to, or drop.

### `EXPLAIN ANALYZE` Is Not Available on SQLite

SQLite has exactly two explain forms: `EXPLAIN` (bytecode) and `EXPLAIN QUERY
PLAN` (strategy text). Neither executes the statement, so there is no measured
plan to return. The capability probe says so, and an `analyze` request raises
`UnsupportedFeatureError` instead of being silently dropped:

```python
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

assert backend.dialect.supports_explain_analyze() is False

try:
    backend.explain(query, ExplainOptions(analyze=True))
except UnsupportedFeatureError as error:
    print(error)  # 'sqlite' dialect does not support EXPLAIN ANALYZE. Suggestion: ...
```

Request `ExplainType.QUERY_PLAN` for the strategy text; drop `analyze` and keep
`format` (SQLite has a single text form and ignores format requests).

## Protocol Checking

You can verify that a backend satisfies the explain protocol at runtime:

```python
from rhosocial.activerecord.backend.explain import (
    SyncExplainBackendProtocol,
    AsyncExplainBackendProtocol,
)

assert isinstance(backend, SyncExplainBackendProtocol)
assert isinstance(async_backend, AsyncExplainBackendProtocol)
```

## Implementing `explain()` in a Custom Backend

1. **Import the appropriate mixin** based on whether your backend is sync or async.
2. **Add it to the class MRO** before the storage backend base class.
3. **Override `_parse_explain_result()`** to return your backend's typed result class.

```python
from pydantic import BaseModel
from typing import Any, Dict, List

from rhosocial.activerecord.backend.base import StorageBackend
from rhosocial.activerecord.backend.explain import SyncExplainBackendMixin
from rhosocial.activerecord.backend.explain.types import BaseExplainResult


class MyExplainRow(BaseModel):
    # Define fields matching your database's EXPLAIN output
    detail: str


class MyExplainResult(BaseExplainResult):
    rows: List[MyExplainRow]


class MyBackend(SyncExplainBackendMixin, StorageBackend):
    def _parse_explain_result(
        self,
        raw_rows: List[Dict[str, Any]],
        sql: str,
        duration: float,
    ) -> MyExplainResult:
        rows = [MyExplainRow(**r) for r in raw_rows]
        return MyExplainResult(raw_rows=raw_rows, sql=sql, duration=duration, rows=rows)
```

You also need to override `format_explain_statement()` in your dialect if your database uses non-standard EXPLAIN syntax.

## API Reference

### `backend.explain(expression, options=None)`

| Parameter | Type | Description |
|-----------|------|-------------|
| `expression` | `BaseExpression` | Any expression except `ExplainStatement` |
| `options` | `ExplainOptions \| None` | Optional explain options (type, format, analyze) |

**Returns**: A `BaseExplainResult` subclass specific to the backend.

### `ExplainOptions`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `type` | `ExplainType \| None` | `None` | `ExplainType.QUERY_PLAN` for query plan mode |
| `format` | `ExplainFormat \| None` | `None` | Output format (backend-specific) |
| `analyze` | `bool` | `False` | Execute the query and include runtime stats (PostgreSQL); SQLite refuses it with `UnsupportedFeatureError` |

### Capability probes

| Probe | SQLite answer | Meaning |
|-------|---------------|---------|
| `supports_explain_plan()` | `True` | `EXPLAIN` / `EXPLAIN QUERY PLAN` both return rows |
| `supports_explain_analyze()` | `False` | SQLite has no statement that executes and measures the plan |

### `SQLiteExplainResult` Methods

| Method / Property | Return Type | Description |
|-------------------|-------------|-------------|
| `analyze_index_usage()` | `IndexUsage` | `IndexUsage.FULL_SCAN`, `IndexUsage.INDEX_WITH_LOOKUP`, `IndexUsage.COVERING_INDEX`, or `IndexUsage.UNKNOWN` |
| `is_full_scan` | `bool` | `True` when no index is used |
| `is_index_used` | `bool` | `True` when any index is used |
| `is_covering_index` | `bool` | `True` when a covering index eliminates table access |

### `SQLiteExplainQueryPlanResult` Methods

Same `analyze_index_usage()`, `is_full_scan`, `is_index_used`, and `is_covering_index` as above, based on the `detail` text from `EXPLAIN QUERY PLAN`.
