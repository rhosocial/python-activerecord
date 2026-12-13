# Backend System

This is an advanced topic for users who want to understand the internal workings of the ORM or need to support a new database.

## Backend Ecosystem

The design intent of `rhosocial-activerecord` is to support multiple database backends. In addition to the SQLite implementation included in the core library, the following independent backend packages are implemented:

* `rhosocial-activerecord-mysql`
* `rhosocial-activerecord-postgres`
* `rhosocial-activerecord-mariadb`
* `rhosocial-activerecord-oracle`
* `rhosocial-activerecord-sqlserver`
* `rhosocial-activerecord-snowflake`
* `rhosocial-activerecord-clickhouse`
* `rhosocial-activerecord-bigquery`
* `rhosocial-activerecord-firebird`

These independent packages can also serve as examples for you to develop custom third-party backends.

## Sync and Async Parity

The SQLite backend included in the core library provides both **synchronous** and **asynchronous** implementations with complete API parity:

- **Sync API**: `SQLiteBackend` — uses the standard `sqlite3` module (built-in)
- **Async API**: `AsyncSQLiteBackend` — requires the `aiosqlite` package

Both implementations share identical method signatures, return types, and behavior, making it easy to switch between sync and async modes when needed.

### Async SQLite Dependencies

The asynchronous SQLite backend requires `aiosqlite` as an additional dependency. Since it's not included in the core dependencies, you need to install it manually:

```bash
pip install aiosqlite
```

Or install the complete package with all optional dependencies:

```bash
pip install rhosocial-activerecord[all]
```

## Contents

* **[Architecture](architecture.md)**: How a backend is composed — the Backend vs. Dialect split, Mixin composition, and the Expression–Dialect–Backend data flow.
* **[Backend Suggestions](suggestions.md)**: The `suggest_*` policy surface — type tables, function catalogue, generated keys, DML write-back, the partition and change-point vocabularies, efficiency advice, and how the families agree end to end.
* **[Database Introspection](introspection.md)**: Query database structure metadata.
* **[Query Explain Interface](explain.md)**: Execute EXPLAIN statements and analyse query plans and index usage.
* **[Partition capabilities](../migration/README.md)**: Table partitioning is exposed through backend suggestions (see the migration chapter) plus the backend CLI's introspection; there is no engine-neutral maintenance-report contract.
* **[Expression System](expression/README.md)**: How Python objects are transformed into SQL strings.
* **[Custom Backend](custom_backend.md)**: Implementing a new database driver.
* **[DML Write-Back](dml_returning.md)**: How INSERT returns the new record or identity, including the single-row and bulk decision flows.
* **[Named Expression](named_expression.md)**: CLI-based expression execution (backend feature, not ActiveRecord).
* **[SQLite Backend](sqlite/README.md)**: SQLite-specific features and capabilities.
  * **[Pragma System](sqlite/backend_specific_features/pragma.md)**: SQLite PRAGMA configuration and inspection.
  * **[Extension Framework](sqlite/backend_specific_features/extension.md)**: Extension detection and management.
  * **[Full-Text Search (FTS5)](sqlite/backend_specific_features/fts5.md)**: FTS5 full-text search capabilities.

## Example Code

Full example code for this chapter can be found at `docs/examples/chapter_03_modeling/`.
