# Backend Suggestions

A backend answers two different questions:

- **Can this be written here?** A capability probe (`supports_*`,
  `format_data_type_*`, `supports_returning_*`) answers whether a particular
  syntax exists and can be rendered.
- **What is the right thing to do here?** A suggestion (`suggest_*`) answers
  which mechanism or declaration the caller should use, given the dialect's
  version and features.

Capability is a switch; a suggestion is a policy value. They must not stand in
for one another: a dialect may be able to spell `RETURNING` and still choose a
different read-back route, and a backend may have no `AUTO_INCREMENT` marker
while still generating integer keys through its own rowid-alias clause.

Every suggestion lives in one of two fixed places:

| Layer | Location |
|---|---|
| Protocols and value objects | `rhosocial.activerecord.backend.suggestion.protocols` and `.definitions` |
| Backend implementations | `rhosocial.activerecord.backend.impl.<backend>.suggestion` |

The request carries only facts the ActiveRecord layer can supply uniformly.
Version (`self.version`) and connection state stay on the dialect or backend,
and the suggestion layer never renders SQL or queries the database.

## The four groups

| Group | Protocols and methods | Value objects |
|---|---|---|
| Data types | `DataTypeSuggestionSupport`: `suggest_data_types`, `suggest_specific_data_types`, `suggest_substitute_types`; `ColumnTypeSuggestionSupport`: `suggest_column_types`, `suggest_specific_column_types`; `DataAdapterSuggestionSupport`: `suggest_data_adapters`, `suggest_specific_data_adapters` — **3 protocols, 7 methods** | `DataTypeSuggestion`, `SpecificDataTypeSuggestion`, `SubstituteTypeSuggestion`, `ColumnTypeSuggestion`, `SpecificColumnTypeSuggestion`, `DataAdapterSuggestion`, `SpecificDataAdapterSuggestion` |
| Functions | `FunctionSuggestionSupport.suggest_functions`; `StringConcatenationSuggestionSupport.suggest_concatenation_function` — **2 methods** | `FunctionSuggestion`, `ConcatenationFunctionSuggestion` |
| Generated key | `GeneratedKeySuggestionSupport.suggest_generated_key` | `GeneratedKeyRequest` / `GeneratedKeySuggestion` |
| DML write-back | `DMLReturningSuggestionSupport.suggest_dml_returning` — **1 method** | `DMLReturningRequest` / `DMLReturningSuggestion` |

The rest of this page explains how the answers fit together. The type and
write-back contracts have their own pages; this page covers the shared model and
the newer generated-key answer.

## Three chains that must agree

A suggestion is only useful if the server agrees with it. The four groups form
three end-to-end chains:

### 1. Data types: three tables → CREATE TABLE → bind and read back

A bare Python field is resolved through three answers:

1. **column class** — which operations `Model.c.<field>` offers
   (`suggest_column_types()`);
2. **DDL declaration** — what the column is created as
   (`suggest_data_types()`, then `suggest_specific_data_types()` for a
   backend's own value classes);
3. **adapter** — how the value is converted at the driver boundary
   (`suggest_data_adapters()`, then `suggest_specific_data_adapters()`).

The three tables describe one value. A field written through the suggested
adapter must read back equal, and the declaration in the table must be the one
the server actually stored.

### 2. Generated key: suggestion → CREATE TABLE → read-back plan

`suggest_generated_key` names the mechanism, the rendered clause or storage type,
and whether the requested options survive. The derivation layer puts that
mechanism into `CREATE TABLE`; the DML suggestion then chooses a read-back
route for the same key. An answer that is `actionable` but whose read-back
plan is `NONE` is a deliberate, reported split — not a promise that the value
can be returned.

### 3. Function and concatenation → typed columns → execution

`suggest_concatenation_function()` says how this dialect concatenates text:
a function name, or `None` for the `||` operator. When it names a function, that
name must be in `suggest_functions()`. The rendered expression then runs over
columns resolved by the type tables, and the result is read back through the
adapter table.

## The generated-key question

`suggest_generated_key(request)` is the only generated-key answer at the DDL
layer. The older one-argument `suggest_generated_value(default_type)` is retired
and has no fallback: a dialect either implements this protocol, or an explicitly
declared identity fails during derivation.

### Request fields

| Field | Meaning |
|---|---|
| `default_type` | The `DataType` the caller would declare without the identity marker; the dialect may replace it (e.g. `SERIAL`) |
| `preference` | Which mechanism the caller asks for; **defaults to `ANY`** |
| `options` | `GeneratedKeyOptions`: `generation`, `start`, `increment`, `minvalue`, `maxvalue`, `cycle` |
| `declared` | `True` when the model carries an explicit `IdentityAttribute` rather than a framework-inferred key |
| `namespace` | Optional sequence namespace |
| `owner` | Optional sequence owner, usually `table.column` |

`GeneratedKeyOptions.generation` is either `BY DEFAULT` or `ALWAYS`; any other
value is rejected when the object is constructed.

### Preference and the no-substitution rule

| Preference | Meaning |
|---|---|
| `ANY` | Ask for the dialect's documented default |
| `AUTO_INCREMENT` | The bare auto-increment marker |
| `IDENTITY` | An inline identity column |
| `SERIAL` | A serial type that embeds the mechanism |
| `SEQUENCE` | A separate sequence object |

`ANY` is the default because most callers have no mechanism preference: they
want "a database-generated key here". A named preference is a requirement. If
the dialect cannot express it, the answer is:

- `action = UNSUPPORTED`;
- `mechanism = NONE`;
- `alternatives` naming the mechanisms this dialect does offer;
- `reason` explaining the refusal.

The dialect never silently substitutes a mechanism the caller did not ask for.
`origin = SUBSTITUTED` is reserved for a caller that explicitly permits a
replacement; the default answer never uses it.

### Answer fields

| Field | Meaning |
|---|---|
| `mechanism` | `AUTO_INCREMENT`, `IDENTITY`, `SERIAL`, `SEQUENCE`, `CLIENT`, `NONE` |
| `origin` | `NATIVE`, `EMULATED`, `SUBSTITUTED`, `ABSENT` |
| `action` | `GENERATE`, `EMBED_IN_TYPE`, `NO_ACTION`, `UNSUPPORTED` |
| `storage_type` | The type the column should be declared as, when the answer changes it |
| `clause` | The expression appended to the column (`GENERATE`) |
| `options` | Per-option reports: `honoured` plus a `reason` when refused |
| `sequence` | A `GeneratedKeySequencePlan` when `mechanism = SEQUENCE` |
| `alternatives` | The mechanisms offered when a preference is refused |
| `reason` | Human-readable explanation, required for refusals |

`actionable` is true for `GENERATE` and `EMBED_IN_TYPE`. `NO_ACTION` means the
field is a plain column and nothing should be added; `UNSUPPORTED` means the
requested mechanism cannot be expressed at all. A dialect that declares no key
mechanism at all may answer `NO_ACTION` even for a named preference (the dummy
dialect does); that says "this field is a plain column", which is different
from `UNSUPPORTED` ("the mechanism you asked for cannot be expressed").
`CLIENT` means the application supplies the value, so it is not a
database-generated key; `NONE` accompanies `UNSUPPORTED` / `ABSENT`.

The origin says where the mechanism comes from:

| Origin | Meaning |
|---|---|
| `NATIVE` | The engine has the mechanism itself |
| `EMULATED` | The backend builds it from other primitives |
| `SUBSTITUTED` | The caller explicitly permitted a replacement |
| `ABSENT` | No mechanism is available |

The value object keeps itself consistent: an `UNSUPPORTED` answer cannot carry
a clause, `EMBED_IN_TYPE` must carry a storage type, and a `SEQUENCE` answer
must carry a sequence plan while every other mechanism must not.

For example, SQLite answers `ANY` and `AUTO_INCREMENT` with
`mechanism=AUTO_INCREMENT`, `origin=NATIVE`, `action=GENERATE`, and its
rowid-alias clause (`AUTOINCREMENT`). `IDENTITY`, `SERIAL` and `SEQUENCE` are
refused with `alternatives=(AUTO_INCREMENT,)`; it does not pretend to have
them.

### Options are reported one by one

`option_reports` records only options the caller actually asked for:

- `generation` counts as requested only when it is `ALWAYS` (`BY DEFAULT` is the
  absence of a request);
- `start`, `increment`, `minvalue`, `maxvalue` and `cycle` count when set;
- each requested option gets `honoured=True` or `honoured=False` plus the
  dialect's reason.

`accepted_option_values` is the helper that turns the survivors into clause
keyword arguments. `cycle=False` becomes `no_cycle=True`, because the identity
grammar has two spellings for cycle control; a refused option is dropped rather
than rewritten.

When the model declared `IdentityAttribute` explicitly, an option the dialect
refuses makes derivation raise a `ValueError` naming the option. A key inferred
from `Optional[int]` degrades to a plain column instead, so shared fixtures can
use the same model on backends without an identity mechanism.

### Sequence answers

A `SEQUENCE` answer carries a `GeneratedKeySequencePlan`:

| Field | Meaning |
|---|---|
| `create` | Whether the caller must create a sequence object |
| `name` | The dialect's suggested name; `None` means the caller names it |
| `owned_by` | The owning column where the dialect supports ownership |
| `options` | The per-option reports that survive |

The plan is a recipe, not SQL. The column itself carries no sequence clause:
the caller creates the object and wires its next value into the column default.
A dialect with a sequence but no ownership support leaves `owned_by=None`; it
does not invent an ownership clause.

## The function catalogue

`FunctionSuggestion` holds the **supported set**:

```python
catalogue = dialect.suggest_functions()
assert isinstance(catalogue.functions, frozenset)
assert "upper" in catalogue          # membership is the whole answer
```

There is no per-name boolean and no per-name reason. A name absent from the set
is simply not claimed. When a backend tracks version windows or extension
availability, its own probe (for example `is_json_function_available`) remains
the place that explains why a name is absent.

`state` separates two situations:

| State | Meaning |
|---|---|
| `"actions"` | The set is this dialect's vocabulary. An empty set means it renders no catalogue function. |
| `"no-protocol"` | The backend publishes no catalogue at all. A function-gated test must skip rather than assume absence. |

The concatenation answer is a separate, single-value suggestion:
`ConcatenationFunctionSuggestion(function=...)`. `function=None` means the
dialect concatenates with the `||` operator; a named function must also be in
the catalogue above.

## Partition DDL vocabulary

The eight partition-lifecycle verbs (`build`, `add`, `drop`, `split`, `merge`,
`retention`, `table_alter`, `table_drop`) plus `scheme_change` all take one
`PartitionRequest`. Every closed set in that request and in the answers is an enum:

| Enum | Where |
|---|---|
| `PartitionStrategy` | `request.strategy` (RANGE, RANGE COLUMNS, LIST, LIST COLUMNS, HASH, LINEAR HASH, KEY, LINEAR KEY, INTERVAL, REFERENCE, EXPRESSION) |
| `PartitionKeyForm` / `PartitionMode` / `PartitionProperty` | key shape, table-wide mode, requested property reports |
| `PartitionFallback` | `answer.alternatives` — a mechanism kind, not SQL text |
| `PartitionSuggestionState` | consumed outcome: `ACTIONS` / `UNSUPPORTED` / `NO_ACTION` (the resolver's `no-protocol` is not a value state) |

The request also carries `subpartition`, `interval`, `cluster_keys` and `source`
so a dialect can express nested partitioning, interval bounds, BigQuery clustering
and Oracle reference constraints without duck-typed plan objects:

```python
from rhosocial.activerecord.backend.suggestion import (
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
)

request = PartitionRequest.for_build(
    PartitionStrategy.RANGE,
    keys=("created_at",),
    definitions=(...),
    subpartition=PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2),
)
answer = dialect.suggest_partition_build(request)
```

An answer is an expression chain (apply it), `False` with `reason` and
`alternatives` (this engine has no such mechanism), or `None` (no action needed).
These three states are never collapsed into one another.

## Overriding a suggestion

Suggestions are defaults, not commands. A model can state its own answer:

| Declaration | Overrides | Effect |
|---|---|---|
| `UseSqlType(...)` | `suggest_data_types` / `suggest_specific_data_types` | Chooses the DDL storage declaration; ordered candidates are preserved and the first renderable one wins |
| `UseColumnType(...)` | `suggest_column_types` / `suggest_specific_column_types` | Chooses the operation set behind `Model.c.<field>`; it never changes storage |
| `UseAdapter(adapter, target_type)` | `suggest_data_adapters` / `suggest_specific_data_adapters` | Chooses the field's value conversion at the driver boundary |
| `UseColumnAttributes(IdentityAttribute(...))` | `suggest_generated_key` | Declares a generated key explicitly and sets `request.declared=True`; carries `generation`, `start`, `increment`, `minvalue`, `maxvalue`, `cycle` |

A user declaration wins over the suggested default. The two type-side markers
are deliberately independent: a field may store one type and offer the
operations of another, and the framework does not reconcile them. An explicit
identity that the dialect cannot honour is an error, not a silent fallback.

```python
from typing import Annotated, Optional
from rhosocial.activerecord.base import (
    IdentityAttribute,
    UseAdapter,
    UseColumnAttributes,
    UseColumnType,
    UseSqlType,
)
from rhosocial.activerecord.backend.expression import StringColumn
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType

class Explicit(ActiveRecord):
    id: Annotated[Optional[int], UseColumnAttributes(IdentityAttribute())] = None
    value: Annotated[int, UseSqlType(TextType()), UseColumnType(StringColumn)]
```

## Backend author checklist

The suggestion layer follows eleven rules, checked by
`.claude/skills/dev-suggestion-contract/scripts/check_suggestion_contracts.py`:

| Rule | Requirement |
|---|---|
| SG-01 | A suggestion protocol contains only `suggest_*` callables |
| SG-02 | Arity: zero-parameter lookup or exactly one annotated request value object (the partition verbs take one `PartitionRequest`) |
| SG-03 | No `context` / `ctx` parameter — context belongs in a frozen request object |
| SG-04 | Every parameter is annotated and not `Any` |
| SG-05 | Every protocol and implementation method has a return annotation |
| SG-06 | Suggestion and request value classes are `@dataclass(frozen=True)` |
| SG-07 | An implementation returns the protocol's value kind, not a bare `str` / `dict` / `list` |
| SG-08 | Suggestion modules contain no SQL text, `RawSQL`, or database calls |
| SG-09 | Protocol bases come after implementation mixins, or stay out of the dialect bases |
| SG-10 | No `*args` / `**kwargs` |
| SG-11 | `suggest_*` implementations live only in the fixed namespace: core `backend.suggestion`, backends `backend.impl.<name>.suggestion` |

The seven type-suggestion modules are named after their families under that
namespace, and the contract test checks both existence and ownership:

| Module | Method |
|---|---|
| `data_type_suggestion` | `suggest_data_types` |
| `specific_data_type_suggestion` | `suggest_specific_data_types` |
| `substitute_type_suggestion` | `suggest_substitute_types` |
| `column_type_suggestion` | `suggest_column_types` |
| `specific_column_type_suggestion` | `suggest_specific_column_types` |
| `data_adapter_suggestion` | `suggest_data_adapters` |
| `specific_data_adapter_suggestion` | `suggest_specific_data_adapters` |

Generated-key, function and DML answers keep the same convention
(`generated_key_suggestion`, `function_suggestion`,
`dml_returning_suggestion`). A backend that does not implement a protocol is
structurally skipped rather than failed; an implemented protocol must keep the
whole contract.

## Contract and joint tests

The per-group contracts live in the testsuite:

- [type suggestions](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/basic/ddl/test_data_type_suggestion_contract.py)
  — framework keys answered, renderable declarations, fresh tables, module placement;
- [DML returning](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/basic/dml/test_dml_returning_suggestion_contract.py)
  — writable/read-back policy, follow-up plans, scopes.

The four groups are then exercised together from
`feature/suggestions/` (bridged in this repository under
[`tests/.../feature/suggestions/`](../../../tests/rhosocial/activerecord_test/feature/suggestions/)):

| Test | What it proves |
|---|---|
| `test_type_triad_lifecycle.py` | one bare field is declared, bound and read back through the three type tables |
| `test_generated_key_lifecycle.py` | the DDL answer is the mechanism in the table, the INSERT gets a key, and the read-back plan can return it |
| `test_function_over_typed_columns.py` | the concatenation answer is in the catalogue, renders, and executes |
| `test_suggestion_shape.py` | preferences are honoured or refused (never replaced), read-back does not rest on a key the DDL declines, and the catalogue is a supported set |

A failure here means a suggestion disagrees with its own backend. A skip is a
documented missing mechanism, never a diluted assertion.

## Related documentation

- [Data Types](expression/types.md) — the type three-table contract and `FRAMEWORK_PYTHON_TYPES`
- [DML Write-Back](dml_returning.md) — the read-back plan and the identity/sequence matrix
- [Modeling: DDLSource Declarations](../modeling/ddl_source.md) — how declarations reach the dialect
- [Custom Backend](custom_backend.md) — where a backend implements its suggestions
- [Executable example](../../examples/chapter_03_modeling/suggestion_resolution.py) — type triad, generated key, concatenation, and an explicit override on SQLite
