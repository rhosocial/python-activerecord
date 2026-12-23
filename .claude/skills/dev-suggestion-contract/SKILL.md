---
name: dev-suggestion-contract
description: Check that backend suggestion protocols, value objects and implementations follow the suggest_* signature contract (typed value objects, no generic context, frozen values, no raw SQL or DB reads in the suggestion layer)
license: MIT
compatibility: opencode
metadata:
  category: development
  level: advanced
  audience: developers
  order: 10
  prerequisites:
    - dev-protocol-design
    - dev-expression-dialect
---

## What I do

I check the **formal definition** of the backend-suggestion mechanism — not whether a
suggestion is factually correct, but whether its shape follows the contract:

- protocols expose only `suggest_*` actions (no `supports_*`, no `format_*`);
- every parameter is a typed value object — never a generic `context` dict, never
  `*args`/`**kwargs`, never SQL text;
- suggestion and request values are frozen dataclasses;
- backend implementations keep the protocol's return kind instead of degrading to
  bare `str` / `dict` / `list`;
- the suggestion layer does not query the database and does not embed raw SQL;
- dialect bases put implementation mixins before protocol bases, so a ``...``-bodied
  protocol does not shadow the implementation.

The short version: **a suggestion is a value returned from a typed decision point,
not a free-form answer assembled from context.**

## When to use me

- Before adding or changing a `suggest_*` method or a `*SuggestionSupport` protocol;
- When adding "context" to a suggestion and unsure whether it is allowed;
- When a backend's suggestion returns a string/dict while the protocol promises a
  value object;
- As a pre-commit / CI gate for `backend/suggestion/` and `backend/impl/*/suggestion/`.

## Rules (the checker is the executable form)

| Rule | Meaning |
|---|---|
| SG-01 | A suggestion protocol contains only `suggest_*` callables |
| SG-02 | Arity: zero-param lookup or one annotated request value object (each partition operation takes its own `Partition<Operation>Request`) |
| SG-03 | No `context` / `ctx` parameter — context belongs in a frozen request object |
| SG-04 | Every parameter is annotated and not `Any` |
| SG-05 | Every protocol and implementation method has a return annotation |
| SG-06 | Suggestion / request value classes are `@dataclass(frozen=True)` |
| SG-07 | Implementation return kind matches the protocol (no bare `str`/`dict`/`list`) |
| SG-08 | Suggestion modules contain no SQL text, `RawSQL`, or DB calls |
| SG-09 | Protocol bases come after implementation mixins (or stay out of dialect bases) |
| SG-10 | No `*args` / `**kwargs` |
| SG-11 | `suggest_*` implementations live only in the fixed namespace: core `backend.suggestion`, backends `backend.impl.<name>.suggestion` (opt-in with `--check-namespace`; the migration facade and type-adaption aggregator are exempt consumer-side entry points) |

Adding a context parameter is allowed only as a **frozen, typed request object** passed
as a single argument to a new decision-point protocol — never as a dict on an existing
method. Extend an existing frozen value object with defaulted fields instead of
changing a landed signature.

## Why these rules exist

Two axioms drive the whole mechanism:

**A. The suggestion layer is where databases that cannot be modelled the same way are
normalized.** If a fact can be expressed as a capability switch or a formatter, it
belongs there; the suggestion layer is the residual set of decisions the caller must
make differently per engine.

**B. Because the ActiveRecord layer asks every dialect the same question, the
signature of one suggestion item must be identical across all backends.** The
request type and the return type are defined in core; a backend implements them, it
does not invent a private shape.

Consequences:

- the request contains only facts ActiveRecord can supply uniformly and every backend
  can interpret;
- the answer contains only values ActiveRecord can act on uniformly;
- version differences are read from the dialect's own state (`self.version`), never
  passed in the request;
- a backend-specific mechanism is a new **enum member or a shared value field**, not a
  new parameter and not a private return type;
- a new input need is first negotiated into the shared schema (with a default), then
  implemented by all backends; a backend must not grow its signature alone.

### Per-rule rationale

| Rule | Why | Without it |
|---|---|---|
| SG-01 | A suggestion protocol is a decision-point interface, distinct from capability (`supports_*`) and rendering (`format_*`) | The suggestion layer becomes a second capability surface; "can" and "should" blur again |
| SG-02 | Uniform arity lets the caller invoke every backend the same way; zero-param is for static lookup, one typed request object for a decision — partition verbs included | Every backend has a different call shape; shared tests cannot be written |
| SG-03 | A generic `ctx` dict lets each backend define different keys; it is an untyped signature divergence in disguise. Context must be a shared frozen request object | The middle layer collapses into per-backend key conventions |
| SG-04 | Annotations are the request schema; `Any` erases it | Field meaning is guessed, implementations drift |
| SG-05 | The return annotation is the other half of the contract | Backends return different shapes and the caller needs branches |
| SG-06 | A suggestion is an immutable decision, not mutable state | Shared values can be mutated; caching and equality become unreliable |
| SG-07 | Forbids degrading to bare `str`/`dict`/`list`; the caller reads fields | One suggestion item answers differently per backend; axiom B fails |
| SG-08 | The suggestion is a pure decision; execution, SQL building and DB access belong to the caller/backend | The layer gains side effects and cannot be tested with a fake dialect |
| SG-09 | Python MRO: a `...`-bodied protocol in the bases shadows the concrete mixin | A backend that implemented the answer silently returns the protocol stub |
| SG-10 | Variable arguments hide the schema, same as SG-03 | The parameter set is not enumerable; the checker cannot enforce it |
| SG-11 | One fixed home per side makes discovery, ownership and contract tests possible | Suggestions scatter across mixins and dialect modules; MRO ambiguity returns |

### Extension protocol

1. Classify the need: a new **shared field** (defaulted) or a new **enum member**.
2. Amend core `backend/suggestion/definitions` and `protocols` first.
3. Update every backend in the same change train; no backend-only parameter or
   backend-only return class.
4. Add a testsuite contract that asks every dialect the same request fixture.
5. Record a version snapshot per backend where the answer legitimately differs.

### Protocol subclassing is optional

A runtime-checkable protocol is satisfied structurally, so a backend mixin may
implement `suggest_*` without inheriting the protocol. Prefer the plain mixin
when the dialect defines its own `__init__`: typing's protocol placeholder
`__init__` can swallow `super().__init__()` and leave the dialect half-built.
Existing mixins that already inherit a protocol may keep doing so; new ones
should not add the base just to claim conformance.


## Running the checker

```powershell
# core (where the protocols and definitions live)
python .claude/skills/dev-suggestion-contract/scripts/check_suggestion_contracts.py src

# one or more backends
python .claude/skills/dev-suggestion-contract/scripts/check_suggestion_contracts.py `
  ../python-activerecord-clickhouse/.worktree/migration/src

# machine-readable / rule reference
python ...check_suggestion_contracts.py src --json
python ...check_suggestion_contracts.py --cheatsheet
python ...check_suggestion_contracts.py src --check-namespace   # include SG-11
```

The checker is pure `ast`: it does not import the code, does not connect to a database,
and skips `tests/`, virtualenvs and caches. Exit 0 = clean, 1 = findings. It reports
method-level violations with file and line so each can be fixed locally.

Do not "fix" a finding by widening the checker or by adding `# noqa`-style suppression
without a documented decision. The rules encode a cross-backend contract; a change to
the contract must be negotiated across all backends and mirrored in the testsuite.

## What it cannot decide

- Whether a suggestion's *content* is correct for the engine (that is the backend's
  conformance tests and docs).
- Whether a value object's fields are semantically complete.
- Whether an unimplemented protocol is a bug: a backend that does not implement a
  protocol is structurally skipped by `isinstance`, which is allowed.

## Further reading

- `.claude/code_style.md` — RawSQL boundary and contribution rules
- `.claude/rules/operation-contracts.md` — build nodes, never SQL strings
- `backend/suggestion/protocols/` — the authoritative protocol surface
- `backend/suggestion/definitions/` — frozen suggestion value shapes
