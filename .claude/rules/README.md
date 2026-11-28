# Rules

How this codebase is built, and what has been tried and rejected. Each file
stands alone; read the one that concerns the change in front of you.

| Rule | Covers |
|---|---|
| [expression-direction.md](expression-direction.md) | `expr -> format` and why the reverse direction is where injection and unreviewable inference live. What a factory signature may accept. |
| [expression-node-design.md](expression-node-design.md) | When a grammar construct is a clause node and when it is a parameter. One expression one formatter; counting paths rather than keywords; the four parameter shapes; why a constraint clause is two levels, not a class hierarchy. |
| [expression-dialect-contract.md](expression-dialect-contract.md) | Expressions as data versus formatters as dialect behavior; construction-time collection and formatting-time validation; `validate_*` rules; capability and versions; reuse / derive / own-outright for backends; feature groups; the ActiveRecord boundary. |
| [column-and-result-types.md](column-and-result-types.md) | Designing column classes; the core / backend / user layering; stating a result type the source cannot settle, and why it is a mixin rather than a keyword. |
| [operation-contracts.md](operation-contracts.md) | What each operation promises once the ten-backend survey measured it: the string boundary refusals, the rendering-name contracts, the temporal result types, the value-layer echo, and where version gates refuse. |
| [static-analysis.md](static-analysis.md) | Making a checker actually check: `py.typed`, a configuration that loads, and the defects that opt out of checking silently. |
| [anti-patterns.md](anti-patterns.md) | The catalogue, with what each one cost. Read this before adding a runtime lookup, a coercion helper, or a `__getattr__`. |
| [declaration-surfaces.md](declaration-surfaces.md) | The three surfaces a model may declare on (table-classmethod, field annotation, framework-managed runtime state), the accessors that replaced the declaration dunders, the special faces (partition key, natural key, locators), R1–R5, and the migration state of the legacy direct-write faces. |
| [constants.md](constants.md) | What a name in capitals has to earn: read once means inline, read across functions means a test pins it, and one name means one shape across every repository. |
| [python-hazards.md](python-hazards.md) | Python spelling and measured surface for the organisation's language-neutral clauses on override order, reflection and enums (expression-dialect.md §11). |
| [introspection.md](introspection.md) | The four introspection rules: nobody spells SQL; core keeps the smallest set and does not arbitrate capability; each backend completes its own semantics; each CLI introspects one connection. |

Two rules decide most of the rest:

1. **Information flows one way**, from a typed object to SQL text. A formatter
   needs an expression to have anything to format, so nothing may manufacture
   the expression it is about to render.
2. **A backend is entirely static.** An IDE and a type checker give a definite
   answer. Nothing is worked out at run time, and nothing is left for the
   caller to assert in a form a checker cannot read.

A third applies to the checks themselves, and it is the one most often skipped:
**a check that was not run cannot have passed.** The defects CI found in one
afternoon — four version gates that could not say no, an argument inserted into
the wrong call — were all in files that had been edited and not tested. Run the
directory.

