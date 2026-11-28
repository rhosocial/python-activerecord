# Sync/Async Parity

Backend and transaction are the foundation of equivalence: the sync/async
parity of the whole framework depends on `StorageBackend` /
`AsyncStorageBackend` and `Transaction` / `AsyncTransaction` being parallel.
ActiveRecord and ActiveQuery depend on the backend, so without an async backend
the async upper layer cannot truly work.

Two chains carry the parity:

- backend chain: `StorageBackend` supports ActiveRecord / ActiveQuery, and
  `AsyncStorageBackend` supports AsyncActiveRecord / AsyncActiveQuery;
- transaction chain: `Transaction` supports `save()` / `delete()`, and
  `AsyncTransaction` supports the async equivalents.

## Rules

1. **Class naming** — every layer on the parity chain adds an `Async` prefix:
   `StorageBackend` → `AsyncStorageBackend`, `Transaction` →
   `AsyncTransaction`, `BaseActiveRecord` → `AsyncBaseActiveRecord`,
   `ActiveQuery` → `AsyncActiveQuery`.
2. **Method naming** — method names are identical between the two variants.
   The `_async` suffix is forbidden; only `async def` differs.
3. **Docstrings** — the first sentence of an async version contains the word
   "asynchronously".
4. **Declaration order** — sync and async versions declare fields and
   properties in exactly the same order.
5. **Functional parity** — anything the sync version provides, the async
   version provides too, including transaction methods. A variant that is
   missing methods is not a parity implementation.
6. **Testing parity** — fixtures, test classes, and test methods mirror each
   other. Async tests use the `async_backend` fixture, an `Async` class prefix,
   identical test method names, and `@pytest.mark.asyncio`.

## When a backend may be sync-only

Not every backend must ship both variants. Follow the driver's native
capability:

- if the driver has no async form, do not force an artificial async wrapper;
- a purely synchronous use case does not need an async backend;
- async support can be added later when the driver enables it.

Document which variants a backend provides, so callers can tell parity from
absence.

## Verification

- Run the parity checker plus the backend's own sync and async test
  directories — a check that was not run cannot have passed.
- Confirm method names, attribute order, docstring wording, and the presence
  of every corresponding method, not just the ones the async path happens to
  use.
