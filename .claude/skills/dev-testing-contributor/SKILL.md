---
name: dev-testing-contributor
description: Testing architecture for rhosocial-activerecord contributors - where backend-owned tests live, what the shared testsuite publishes, which feature directories a backend must import, provider pattern, and protocol-based feature detection.
license: MIT
compatibility: opencode
metadata:
  category: testing
  level: intermediate
  audience: developers
  order: 6
  prerequisites:
    - dev-backend-development
---

# Testing Architecture for Contributors

Tests come from two different places with different owners. Mixing them up is
the most common way to put a test in the wrong repository.

Sync/async parity rules themselves live in `rules/sync-async-parity.md`; this
guide covers where tests live and how a backend consumes the shared suite.

## 1. Two test universes

| Universe | Where it lives | Who writes it | What it verifies |
|---|---|---|---|
| Backend-owned tests | each backend repo, `tests/rhosocial/<backend>_test/feature/backend/` | that backend's maintainers | driver behavior, dialect SQL, type adapters, connections, concurrency |
| Shared testsuite tests | `python-activerecord-testsuite/src/rhosocial/activerecord/testsuite/feature/` | testsuite maintainers | framework behavior that must hold identically on every backend |

Backend-owned tests are **not** imported from the testsuite; each backend writes
its own. Shared feature tests are authored once and imported by every backend
through bridge files and `collect_ignore_glob`. A backend never rewrites a
shared feature test.

A quick decision rule: does the test ask *how this particular backend behaves
internally*? Then it belongs in that backend's own tree. Does it ask *how the
ORM behaves over any backend*? Then it belongs in the shared suite.

## 2. The `feature/` tree: what a backend imports

The testsuite's `feature/` directory is not one uniform thing. Import
requirements differ by subdirectory.

| Subdirectory | Owner / role | Backend imports it? |
|---|---|---|
| `feature/rules/` | rules governing backend **and** ActiveRecord test code | **Yes, but only `feature/rules/backend/`** |
| `feature/rules/contracts/` and the rest of `feature/rules/` | implementation of those rules | No — internal to the rules machinery |
| `feature/backend/` | a placeholder reserved for a backend's own tests | No — the testsuite ships no test category here |
| every other `feature/*` (`basic`, `query`, `relation`, `ddl`, `interface`, `mixins`, …) | shared framework contracts | **Yes — required** |

### `feature/rules/`

These are rules about test code, not tests of engine behavior. They check that a
backend publishes the right kinds, formatting, layering, and capabilities, and
that ActiveRecord-side test code obeys the same contracts.

A backend developer imports **only `feature/rules/backend/`** — the wrapper
tests such as `expression/`, `capability/`, and `layering/`. The `contracts/`
modules underneath are the implementation of those wrappers; a backend does not
import or copy them. Adding a new rule happens in the shared testsuite, not in
a backend.

### `feature/backend/`

This is a placeholder for tests a backend owns. The shared testsuite contains
no backend test category here; a backend's real `feature/backend/` tree lives in
its own repository. Do not put backend-specific tests into the testsuite's copy,
and do not expect to import tests from it.

### Other `feature/` topics

These are testsuite-owned contracts and a backend **must** import them. Each
topic defines a provider interface in `interfaces.py`, shared fixtures, and
sync/async test files. The backend implements the provider so the tests can
build models and connect, then registers it. `requires_protocols` /
`requires_functions` decorators skip cases a backend cannot support — skipping
by declared capability is correct; rewriting the test is not.

```text
testsuite/feature/<topic>/
├── conftest.py       # topic fixtures and skip logic
├── interfaces.py     # provider contract the backend implements
├── fixtures/         # shared fixture model classes
├── test_*.py         # generic sync test
└── test_*_async.py   # generic async test
```

## 3. Other top-level categories

```text
testsuite/
├── feature/     # required contracts, imported by every backend
├── benchmark/   # optional, provider-backed workloads
└── realworld/   # a directory of links only — no tests
```

`benchmark/` follows the provider pattern like `feature/`. Its `backend/`
subdirectory is the exception: it is contract-only, and each backend owns its
own benchmark files because placeholders, DDL, insert ids, and RETURNING differ
per database. Do not register a benchmark provider for it.

`realworld/` is deliberately **empty of test code**. It is a directory of links:
each real application is recorded as a short description plus a link to the
actual project, which validates the framework by being built with it. Do not
add interfaces, fixtures, or `test_*.py` files there; do not "fill it in" as a
new test category.

## 4. Provider pattern

Shared tests never import a concrete backend. They depend on a provider the
backend implements:

- the topic declares an interface in `interfaces.py` (models, fixtures,
  connection setup);
- each backend implements it and registers the implementation in
  `tests/providers/registry.py`;
- the tests consume only that interface, so the same test body runs on every
  backend.

If a test needs a model or a connection, ask the provider. Direct imports of a
concrete backend inside a shared test are a layering violation.

## 5. Sync/async parity

The rules are in `rules/sync-async-parity.md`: identical method names, `Async`
class prefix, `async def` for the async variant, matching declaration order and
docstrings, functional parity, and mirrored test files (`test_x.py` /
`test_x_async.py`). Apply them to both shared tests and a backend's own parity
tests. Parity is checked by the repository's parity checker; run it, do not
eyeball it.

## 6. Protocol-based feature detection

Shared tests declare what a backend must support instead of branching on its
name. Define a `Protocol` for the capability, expose a `supports_*()` probe, and
let the test skip by declaration. A backend that cannot answer the probe fails
closed. This keeps the test backend-agnostic and makes a missing capability
visible rather than silently rendered as something else.

## 7. DDL comes from the expression system

Shared fixtures describe tables with expression nodes, not `.sql` files. A table
fixture carries a `source`; `create_schema` builds a `CREATE TABLE` statement
with `build_create_table_statement(source, backend.dialect)` and executes it
through the backend, with `build_create_index_statements` for its indexes.
`drop_schema` does the mirror. No SQL text file is shipped or loaded.

Consequences:

- DDL is generated by the backend's own dialect, so spelling differences stay
  inside the backend and the shared test never names a server.
- A table with no `source` is a projection: something else creates it, and the
  schema helper skips it.
- A test does not write ad-hoc DDL. Declare the table in the topic's fixtures
  and let the schema helper create and drop it.
- `seed` inserts canonical rows through the model and passes values through
  untouched. A fixture that needs backend-specific value preparation is
  describing a backend, not a fixture.

## 8. Python-version fixtures

When a fixture needs syntax that does not exist on every supported interpreter,
do not gate the test with a version check. Provide a baseline module plus one
versioned module per interpreter that changes the syntax: `models.py` (the
3.8-compatible baseline), `models_py39.py`, `models_py310.py`,
`models_py311.py`, `models_py312.py`, `models_py314.py`. A versioned file
declares `__requires_python__` and adds only the probe that needs the newer
syntax; every other name falls back to the baseline.

Selection happens in the fixtures package's `__init__.py`: `resolve(name)`
walks the version modules newest-first, skips entries whose requirement is above
the running interpreter, imports the module, and returns the first class that
defines the name; otherwise it falls back to `models`. The test imports through
`resolve`, so which class is delivered is a fixture decision, not a test branch.
Interpreters without a dedicated file inherit the newest applicable one.

A backend imports shared fixtures through thin bridges; it does not copy the
versioned modules. If a backend's own fixtures need newer syntax, use the same
pattern locally.

## 9. The minimum parallel unit is the directory

Each test directory declares its unit once in `conftest.py`:

```python
DECLARATION = Declaration(
    parallel=True,        # group this directory's tests per scenario for xdist
    uses_database=True,   # this scope opens a database
    requires=(...),       # dialect answers the fixtures depend on
)
```

- One group = one directory = one database = one declaration = one operation
  set. The database name is derived from the path below `feature/` /
  `benchmark/`, so two directories cannot collide on a schema.
- `parallel=True` adds an `xdist_group` keyed by `(directory, scenario)`; tests
  sharing a database land on one worker. Declaring nothing means unlimited
  parallel — a `conftest.py` or a `database` fixture alone is *not* serial
  intent. `Declaration(parallel=False)` opts out explicitly.
- Database use is opt-in. `uses_database` defaults to `False`, and a test that
  requests `database` / `schema` / `database_config` from an undeclared scope is
  refused at collection time. Scopes that only render or compute declare
  nothing and open no connection.
- Parallel runs must use `--dist=loadgroup`; any other distribution is a
  `UsageError`, because splitting a directory's shared tables across workers
  would break it. `-n 4` is the working default.
- Declarations are inherited from parent directories. Put the declaration at
  the directory that owns the resource, not in a test module.

## 10. Running tests

```bash
# Shared suite from a backend worktree
PYTHONPATH=tests python -m pytest -q -p no:warnings -n 4 --dist=loadgroup

# Only the imported rules wrappers
PYTHONPATH=tests python -m pytest -q tests/rhosocial/<backend>_test/feature/rules/backend

# One shared topic
PYTHONPATH=tests python -m pytest -q tests/rhosocial/<backend>_test/feature/basic
```

Backend-owned `feature/backend/` trees that share database or IO state declare
a parallel policy in their conftest and are pinned to one worker per scenario;
pure formatting and expression tests run unlimited. `-n 4 --dist=loadgroup` is
the working default for this suite.

## 11. Writing a new shared test

1. Put it in the right universe — shared contract or backend-owned internal.
2. If shared, define or extend the topic's provider interface; do not import a
   concrete backend.
3. Add the sync file and its async mirror with identical test method names.
4. Declare tables as fixtures with expression nodes; do not add a `.sql` file.
   For syntax that varies by interpreter, add a versioned model module and
   import it through `resolve`.
5. Declare the directory's parallel unit and database use in `conftest.py`.
6. Declare capability requirements with protocols / `requires_*` decorators.
7. Run the whole topic directory with `--dist=loadgroup` — a check that was not
   run cannot have passed.

## 12. Common issues

- **Circular imports in shared tests** — keep backend imports behind
  `TYPE_CHECKING` and go through the provider.
- **A backend-specific test in the shared suite** — move it to that backend's
  own `feature/backend/` tree.
- **A shared test that names a backend** — replace the name with a capability
  probe or provider method.
- **Missing async mirror** — either add it or explicitly exclude the variant;
  do not leave it implicitly absent.
- **Trying to populate `realworld/`** — it stays links only by design.
