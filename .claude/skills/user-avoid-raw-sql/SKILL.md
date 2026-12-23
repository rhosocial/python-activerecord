---
name: user-avoid-raw-sql
description: Keep queries typed - avoid RawSQL/RawSQLPredicate and raw-string conditions in where/having/JOIN on; use FieldProxy and expression nodes instead
license: MIT
compatibility: opencode
metadata:
  category: querying
  level: intermediate
  audience: users
  order: 9
  prerequisites:
    - user-getting-started
    - user-modeling-guide
---

## What I do

Help you turn "SQL you can write" into "expressions the framework can reason about":

- Application queries: no raw SQL strings in `where()`, `having()`, or JOIN `on`;
- Expression construction: no `RawSQL` / `RawSQLPredicate` for values, predicates, CTE bodies,
  or set-operation operands;
- Framework development: know why the two classes still exist, where they are allowed,
  and how to check a checkout for leaks.

The short version: **raw SQL is a boundary capability, not a default style**. A typed expression
can be rendered by a dialect, checked by capability gates, and round-tripped through
serialization. Raw text supports none of those.

## When to use me

- You are about to write `User.query().where("age >= ?", (18,))` or concatenate SQL fragments;
- You want to put SQL text into a CTE, UNION, RETURNING, `COUNT(*)`, TTL, or a generated column;
- You found `RawSQL` in the docs and want to know whether it is recommended;
- You maintain the framework and need to know whether internal code may use the class.

## Why the classes are still here

`RawSQL` / `RawSQLPredicate` embed caller-vouched text verbatim. They are an unsafe escape hatch:

- no capability gate: the framework cannot tell whether the target engine accepts the SQL;
- `REGISTER_BY_DEFAULT = False`: they cannot be rebuilt safely from a serialized artifact;
- the node tree is opaque: names, operands, aliases, and window clauses are invisible.

They remain only for compatibility with APIs that historically accepted string parameters and
for values the caller explicitly vouches for. **Kept does not mean recommended**, and it does not
mean internal code may depend on them.

## Prefer typed constructs

### where / having: FieldProxy and function nodes

```python
# Discouraged: compatibility string overload, caller-vouched text
User.query().where("age >= ? AND status = ?", (18, "active"))

# Preferred: typed predicates
User.query().where((User.c.age >= 18) & (User.c.status == "active"))

# Discouraged
User.query().group_by(User.c.role).having("COUNT(*) > ?", (5,))

# Preferred
from rhosocial.activerecord.backend.expression import func
User.query().select(User.c.role, func.count().as_("count")) \
    .group_by(User.c.role).having(func.count() > 5)
```

The string overload only converts placeholders; it never turns user input into SQL structure.
Values must travel through a separate params tuple.

### JOIN conditions

```python
# Discouraged
Order.query().inner_join(User, on="orders.user_id = users.id")

# Preferred
Order.query().inner_join(User, on=(Order.c.user_id == User.c.id))
```

### A star is not always the same star

| Meaning | Correct node |
|---|---|
| row-count star in `COUNT(*)` | `RowCountWildcard` (`count(dialect, "*")` builds it) |
| all columns in `RETURNING *` | `AllColumnsWildcard` |

They are different contracts and are not interchangeable. Framework internals already handle
this; at the application level use the factory functions.

### CTEs and set operations

Hand a query object (or a `QueryStatement`) to `with_cte()` / `union()` instead of rendering SQL
text yourself:

```python
cte = CTEQuery(backend=User.backend()).with_cte(
    "adults", User.query().where(User.c.age >= 18)
)
```

`format_cte_clause` adds the surrounding parentheses. Do not wrap the body in a node that adds
another pair.

### DDL and storage clauses

Express `ENGINE`, `ORDER BY`, `PARTITION BY`, `TTL`, and `SETTINGS` with the corresponding storage
option nodes. Do not pass `RawSQL("ts + INTERVAL 90 DAY DELETE")`. If a backend lacks a typed node
for a clause, ask the backend maintainer to add one rather than introducing raw text.

## Decision rule

Ask in order:

1. Can a field proxy or function node express it? Use that.
2. Is it a legacy string overload of `where` / `having` / `on`? Kept for compatibility only;
   never concatenate user input.
3. Is it an engine-specific capability? Probe with `supports_*` and carry it in a typed node
   plus a dialect formatter.
4. Only if none of the above works and the caller genuinely vouches for the text, use
   `RawSQL` / `RawSQLPredicate` — document why, and guarantee no user input is embedded.

## Checking a checkout

The skill ships a dependency-free checker with a documented allowlist:

```powershell
python .claude/skills/user-avoid-raw-sql/scripts/check_raw_sql_boundary.py src tests docs
```

Useful options:

```powershell
# machine-readable findings for CI or a report
python .../check_raw_sql_boundary.py . --json

# temporarily allow an extra path (fnmatch glob, '*' spans directories)
python .../check_raw_sql_boundary.py . --allow "*/my_package/legacy_compat.py"

# skip an extra directory name
python .../check_raw_sql_boundary.py . --skip generated

# print the typed replacement table
python .../check_raw_sql_boundary.py --cheatsheet
```

The command exits 1 when it finds an out-of-bound reference and 0 when clean.
Do not widen the allowlist to silence a finding: fix the code or move the construct behind a
typed node. The allowlist is a list of *retained boundaries*, not a suppression file.

## For framework contributors

Rules, matching `.claude/code_style.md`:

- **Keep**: the two class definitions, tests written specifically for them, the docs that
  introduce them, the public exports, the string overloads, and permissive API parameters that
  accept caller-supplied instances (do not add `isinstance` rejection checks).
- **Forbid**: internal hard-coded uses - factories assembling function calls, stars, CTE or
  set-operation wrappers, DDL defaults, a strict guard naming the class, using them as fixtures
  to test something else, or documenting other features with them.
- **Require**: every retained public entry point must say it is unsafe and must be used with
  caution, in code comments and in docs.

When adding a new node, give it `REGISTER_BY_DEFAULT = True`, a `format_method`, a dialect
formatter, and a capability gate where the syntax is engine-specific. Never add another
caller-vouched text node without an explicit decision.

## Further reading

- `docs/en_US/backend/expression/core.md` - RawSQL / RawSQLPredicate sections and safety warning
- `docs/en_US/querying/active_query.md` - warning on the `where()` string overload
- `.claude/code_style.md` - RawSQL / RawSQLPredicate boundary rules
- `.claude/rules/operation-contracts.md` - build nodes, never SQL strings
