# Expression–Dialect Contract

Rules for expressions, dialect formatting, and the boundary between core and
concrete backends. Each rule is stated once, in natural language; the skill
`dev-backend-reuse-override` shows how to apply them.

## Expressions and formatters

- An expression is data: a typed description of a SQL construct. It carries no
  rendering behavior and never produces SQL itself.
- A formatter is dialect behavior: given an expression, it emits SQL text and
  bind parameters.
- The expression-class ↔ formatter binding is one-to-one in both directions.
  Every concrete expression declares exactly one formatter; no formatter serves
  two expression classes.
- Information flows one way: caller builds an expression, a factory composes
  expressions, the dialect renders. A formatter never manufactures, guesses, or
  parses back the expression it is about to render.

## Construction and validation

- At instantiation an expression collects parameters only. It does not ask the
  dialect whether a value is legal there.
- Every rendering difference — spelling, operator symbol, whether a clause
  exists — is captured at construction as a parameter or as a distinct node
  class.
- Validation happens at formatting time. A formatter reads the node's
  parameters and the dialect's capability switches, then either renders or
  fails fast.
- Validation functions are contract members named `validate_*`:
  1. a name is globally unique — it answers one framework-level question, not
     one private copy per backend;
  2. the signature is `(self, expr)` and the `expr` annotation matches the
     `format_*` that calls it;
  3. success returns `True`, failure raises a validation error — never return
     `False` for the caller to interpret;
  4. one condition per function; a second rule gets a second function;
  5. it is called by its matching `format_*` before any spelling;
  6. a backend with a different rule overrides the same name — it does not
     invent a second name.
- Formatting is pure concatenation. It never scans, parses, or rewrites the SQL
  it has produced. The only inlined value is one the caller explicitly asked to
  inline for a position that cannot take a bind placeholder.
- A formatter decides nothing from the *shape* of a spelling. `startswith`,
  `endswith`, `split`/`rsplit`, `partition`/`rpartition`, `find`/`index`/`rfind`/
  `rindex`, `count`, `removeprefix`/`removesuffix`, and substring tests
  (`x in "literal"`, including `any(token in …)` scans) are absent from every
  `format_*` and `_format_*` method, nested helpers included. Equality,
  membership in a set/list/tuple/dict of exact values, case normalisation, and
  the non-deciding `strip`/`lstrip`/`rstrip`/`replace` remain allowed. A name is
  not an identity: when a spelling would choose a branch, the choice belongs to
  the value object at construction (a `QualifiedIdentifier`, an enum member, a
  validated address), and the formatter only asks it. Gating a clause on a
  server version that every supported version already has is the same mistake in
  `supports_*` form — answer `True`, do not fabricate an unsupported verdict.
  Enforced by the shared rule contract **SRC-08** (`formatter_purity.py`), which
  every backend's rule suite runs unchanged.
- A factory must not accept a loose value typed `Any` or
  `Union[str, BaseExpression]` and leave something downstream to decide whether
  it is a column name or a value. That signature invites a guess at the call
  site, where the reader cannot tell what will be rendered.
- Parsing rendered SQL back into a domain object is forbidden. If a name must be
  understood, that is a parser for a grammar nobody needed.

## Capability and versions

- Capability switches (`supports_*`) decide whether an expression can be
  rendered; unsupported means fail fast at formatting time.
- Switches are published so callers can anticipate support before rendering —
  for example, whether RETURNING is available.
- Capability may depend on server version and configuration. The dialect that
  knows the server decides.

## Core and backend

- Core implements the SQL standard and widespread database facts; `dummy` is
  its runnable reference.
- A concrete backend has exactly three ways to handle an expression:
  1. **Reuse** — core already expresses the concept completely; the backend
     does nothing.
  2. **Derive** — core names the concept but this backend needs an extra
     parameter, a different storage, or a different spelling. Subclass the core
     class, add only what is missing, and give it its own formatter.
  3. **Own outright** — the concept exists in neither the standard nor a
     sibling backend. Define a backend-prefixed class with no core counterpart.
- A backend never reuses another backend's expression classes, switches, or
  formatters. Siblings are independent; being identical today is not a reason
  to share.
- A difference in spelling or size is not a reason for a second class. Use the
  family's synonym / spelling mechanism.
- A derived class may add constructor parameters but must not rewrite the core
  parameter list. If it narrows the signature, the class identity must narrow
  with it.
- A derived class that adds a field must bring its own formatter. A core
  formatter cannot read what it does not know, and silently dropping the field
  is the failure mode, not an error.
- Protocol changes are shared contracts: research every implementation, keep
  the change minimal and composable, and implement it across core and every
  backend together.

## Feature groups

- A dialect is composed of feature groups. Each group is a set of capability
  switches (optional), validation functions (optional), and format functions.
- Generic mixins hold the standard implementation once. A concrete dialect
  composes the mixin/protocol pair and overrides a method only when its real
  behavior differs.
- Never re-declare a method merely to return what the mixin already provides.
- If core has no such feature group, it is a backend-owned definition, not an
  override.

## Boundary

- ActiveRecord is a user of the backend; the backend never knows ActiveRecord
  exists.
- A dialect does not grow helpers whose only purpose is serving an ActiveQuery
  feature, and does not infer intent from string characteristics.

## Checks

- Rendering is not validation. A statement that renders may still fail on a
  real server; test against one.
- A refusal that names the missing capability is correct behavior, not a test
  failure.
- A check that was not run cannot have passed. Run the whole directory, not
  just the files you edited.
