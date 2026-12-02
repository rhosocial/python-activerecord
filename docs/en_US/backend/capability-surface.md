# The Generic and Specific Layers

A dialect is not one class. It is two layers that have to agree: a **generic**
vocabulary that describes what SQL dialects in general can be asked, and a
**specific** implementation that answers those questions for one engine.

This page is about how the two cooperate, how a capability is addressed, and how
to ask a running system what it actually answers.

## Two vocabularies, one address space

A **capability group** is one domain of questions with one master switch. Group
names carry the layer that owns them:

| Prefix | Declared in | Means |
|--------|-------------|-------|
| `generic:<group>` | `rhosocial.activerecord.backend.dialect` | shared vocabulary — every dialect may be asked this |
| `<backend>:<group>` | `rhosocial.activerecord.backend.impl.<backend>` | that engine's own vocabulary |

There is no `core:` prefix. Core owns the shared vocabulary, and spelling its own
groups with its own name would read as one more backend among others.

The name is derived from the **module**, not from the class: a mixin's group is
the leaf of the module it is declared in. That is why a domain lives in a module
named after itself, and why moving a class between modules renames its group.
A camel-case class name is only a fallback, because a decomposition splits names
the language spells as one word — `DateTimeSupport` would become `date_time`
while the module and the type beside it say `datetime`.

A capability that needs a new member creates a new group. It extends an existing
generic group only if the member belongs to the same domain for every dialect.

### How a specific layer answers

Three ways, in decreasing preference:

1. **Compose the generic class** and let its implementation stand. The answer is
   `reuse`, and the dialect inherits both the switches and the formatters.
2. **Compose it and override** where the engine differs. The answer is `override`.
   An override changes the implementation, never the identity: a switch still
   takes no argument, and a validator still follows the formatter it checks.
3. **Declare a new domain** for vocabulary the shared layer does not have. Every
   member there is `proprietary`.

A specific class that simply re-declares a member its dialect does not compose is
the arrangement to avoid: it makes "the dialect answers yes" and "the dialect has
no such group" true at once. Answer from the domain the question belongs to.

### Composing selectively, and what "absent" means

Generic includes features an engine may not have at all. Two strategies are
legitimate, and they differ in one place — whether the switch and the formatter
are split apart:

| | Compose wholesale | Compose selectively |
|---|---|---|
| Group on the surface | exists | does not exist |
| Switches | generic's answer | must be declared by the backend, or absent |
| Formatters | reachable | unreachable |
| Risk | a formatter renders SQL the engine rejects, unless the mixin validates first | callers gating on the switch get no answer unless it is declared |
| Upkeep | none when generic grows | one decision per backend when generic grows |

The recommended default for a real engine is **selective composition**: generic's
partitioning is still being reshaped, and a wholesale inheritor silently
advertises a subset nobody verified. Wholesale composition fits only a dialect
whose purpose is to exercise the generic code — which is what the dummy dialect
is for.

Selective composition produces a hybrid that is deliberate, not sloppy: the
domain is absent, and the switch is declared on the backend so a caller gating on
it gets `False` rather than `AttributeError`. That is the "refused" half of
"absent or refused", and it is what keeps the two distinguishable.

When an engine gains a feature in a later version, the backend composes the
subset **and** gates its master switch on the version floor
(`version_at_least(N)`). Wholesale composition has nowhere to put that gate.

## Four states, read from provenance

A member's state is *whose declaration is in force*, not what a switch answered:

| State | Meaning |
|-------|---------|
| `reuse` | generic's implementation is in force |
| `override` | the backend replaced generic's |
| `proprietary` | vocabulary generic never declared |
| `absent` | nothing declares it |

Switch values are tallied separately, in three: `yes`, `no`, and `unresolved`.
An `unresolved` probe is one that raised — a fact about the server (version, a
compile-time extension), not a missing capability. Reporting it as `no` would
report a refusal nobody made.

## Asking a dialect what it answers

```python
from rhosocial.activerecord.backend.dialect import describe_dialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

surface = describe_dialect(SQLiteDialect())
surface["totals"]      # groups, generic/specific split, members, reuse/override/proprietary
surface["groups"]      # per group: layer, members, counts, switch tally
surface["differences"] # where the answers differ from the shared vocabulary
```

`describe_dialect` needs only the dialect **class** — no connection. That is what
lets it answer for a server that is not running, and what lets a backend's `info`
command work offline.

`differences` has two shapes, and both are differences: a `generic:<group>` whose
members this backend declares (the shared vocabulary is present and partly
replaced), and any `<backend>:<group>` at all (vocabulary the shared layer never
declared). A group that is wholly generic's own answer is the agreement, and is
not listed.

### The diagnostic view

`describe_dialect(..., include_member_detail=True)` adds, per member, its role,
value, the class whose declaration is in force, the signature and any unresolved
reason. It is off by default: it repeats a fully-qualified class name per member
and dominates the payload — on SQLite, 21 KB of summary against 216 KB with
detail.

The provider is the part that earns its place. A member whose provider is the
dialect class itself means the answer was written in the composition skeleton
rather than in the domain that owns the question, and that shape is precisely how
a capability group comes to exist nowhere while the answer keeps working when
called.

`render_support_lines(surface, verbose)` renders the same data as text, and
follows the data: member rows appear only when the surface carries them, so a
summary prints as the group table and a detailed surface prints the extra rows.
Both backend CLIs use it, which is why the layout is defined once rather than ten
times.

## Where to look next

- **[Backend Architecture](architecture.md)** — the two halves of a backend, and
  how capability is negotiated with a connected server
- **[Dialect Introspection](introspection.md)** — what the catalogue says about
  declared objects, which is a different question from what the dialect answers
- **[Custom Backend](custom_backend.md)** — assembling a backend from these same
  mixins and protocols
