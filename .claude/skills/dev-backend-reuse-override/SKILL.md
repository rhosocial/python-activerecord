---
name: dev-backend-reuse-override
description: Decide and implement how a concrete backend handles an expression or protocol — reuse the core class outright, derive from it with backend-specific parameters, or own a backend-only definition; covers formatter and validate_* overrides, feature-group composition, and the checks that catch silent drift.
license: MIT
compatibility: opencode
metadata:
  category: architecture
  level: advanced
  audience: developers
  order: 9
  prerequisites:
    - dev-protocol-design
    - dev-expression-registry
---

# Backend Reuse and Override

This skill answers one practical question for a backend developer: **when core
provides an expression or a protocol, do I take it, extend it, or write my own?**

The rules themselves are listed in `rules/expression-dialect-contract.md`. This
skill is the decision procedure and the implementation checklist.

## 1. The decision tree

Start with one question: **does core already name this concept?**

| Situation | Decision | Backend work |
|---|---|---|
| Core expresses it completely, including the spelling this server writes | **Reuse** | None. Import the core class and its formatter; zero backend code. |
| Core names the concept, but this backend needs an extra parameter, a different storage, or a word no core formatter writes | **Derive** | Subclass the core class, add only what is missing, write an own formatter, and set a backend-prefixed `name`. |
| The concept exists in neither the standard nor any sibling backend | **Own outright** | Define a backend-prefixed class with no core counterpart. |

Two things never justify a new class on their own:

- a **different spelling** of the same storage — use the family's synonym /
  spelling mechanism;
- a **different size** that is still the same concept.

Derive on capability or storage, never on how two names sound.

## 2. Reuse

Reuse is the default and the goal: core absorbs as much as possible so a backend
stays small.

- Import the core expression directly.
- Do not create a thin subclass that only renames it. Such a class has no
  formatter of its own, breaks the one-to-one binding, and makes equality and
  schema diffs disagree.
- If the class needs a formatter this backend does not provide, that is not
  reuse — it is a proprietary definition (case 3), and the backend must own the
  rendering entry point.

## 3. Derive

A derived class carries something core lacks. State what that is in the
docstring; a docstring that justifies the class with the wrong argument invites
its deletion.

Rules for the derivation:

- Add constructor parameters; keep every core parameter. Adding is safe.
- Do **not** rewrite the core parameter list. A narrowing is allowed only when
  the class identity narrows with it — for example pinning `unsigned=True` while
  keeping the field in the identity table so equality still separates the two
  cases. Narrowing the signature while leaving the field in the identity is a
  defect: equality reads a field the constructor cannot supply.
- Bring an own `format_*`. A core formatter takes the core base type and reads
  only fields it knows. Hand it a derived field and it renders happily while
  dropping the new parameter — silent loss, not an error.
- Set a backend-prefixed `name` and make parsing return this subclass. Dispatch
  routes on the name, so the derived formatter is reachable.
- If the class inherits a validation function, override the **same name** when
  the rule differs; do not add a second name.

## 4. Own outright

Use this only when no core class and no sibling names the concept.

- Prefix the class name with the backend name.
- There is no core base to specialise; core may supply an empty marker base if
  dispatch needs one.
- Write both the formatter and any validation function the family expects.
- Never import a sibling backend's class, switch, or formatter to avoid writing
  your own. Backends are independent; sharing welds their fates.

## 5. Protocols and mixins

A feature group is three parts: capability switches (`supports_*`), validation
functions (`validate_*`), and format functions (`format_*`). The first two are
optional.

- A protocol declares the promise; a mixin provides the standard implementation.
- A concrete dialect composes the pair and inherits it untouched.
- Override a method **only when the backend's real capability or behavior
  differs**. Never re-declare a method just to return what the mixin already
  returns — that makes the override seam invisible in a diff.
- Capability switches default to the conservative answer (`False` for a probe
  that would emit unsupported SQL), so a dialect declares only what it really
  has.
- If core has no such feature group, it is a backend-owned definition, not an
  override. Overriding something that does not exist is the shape that breaks
  the shared contract.

### Validation functions

A validation function is a contract member with four rules:

1. one globally unique `validate_*` name answering one framework-level question;
2. signature `(self, expr)`, with the same `expr` annotation as the calling
   `format_*`; return `True` on success, raise on failure;
3. one condition per function — a second rule gets a second function;
4. called by the matching `format_*` before spelling; a backend with a different
   rule overrides the same name.

A helper that checks a string, a version number, or a configuration field is
not a validation function in this sense: it answers "is this word/version
valid?", not "can this expression be formatted here?". Keep such helpers as
private helpers, not as `validate_*` contract members.

## 6. Checklist

- [ ] Does core already name the concept? Reuse, derive, or own — pick one.
- [ ] If deriving, what does the class carry that core lacks? Say it in the docstring.
- [ ] Core parameters kept; any narrowing is matched by the class identity.
- [ ] The class has its own formatter and honours or refuses every inherited
      parameter — never drops one.
- [ ] `name` carries the backend prefix and parsing returns this subclass.
- [ ] No sibling backend's class, switch, or formatter is imported.
- [ ] Protocols are composed, and overrides are a real difference rather than
      a restatement of the mixin.
- [ ] `validate_*` follows the four rules; backend-specific rule differences
      override the same name.
- [ ] Tests assert the rendering difference, not just that the class exists.

## 7. Common failures

| Failure | Why it is wrong |
|---|---|
| A second name for a concept core already has | No formatter of its own; equality and schema diffs disagree |
| Two expression classes sharing one formatter | The one-to-one binding is gone; dispatch cannot tell them apart |
| A derived field that the core formatter silently ignores | Wrong SQL with no error — worse than a refusal |
| Cross-backend inheritance | One backend's change silently changes another |
| Narrowed signature, unchanged identity | Equality reads a field the constructor cannot supply |
| Override returning the mixin's value | Hides the override seam and makes review impossible |
| `validate_*` taking a name or version instead of `expr` | Answers a different question; not the formatter's validation contract |

## 8. Verification

- Render with the backend dialect and compare against the expected SQL. A class
  that merely imports is not evidence it renders correctly.
- Test against a real server when the difference is a capability: rendering is
  not validation, and a statement that formats may still be refused.
- Run the directory the change touches, not just the edited file. A check that
  was not run cannot have passed.
