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

## The suggestion families

| Family | Protocols and methods | Value objects |
|---|---|---|
| Data types | `DataTypeSuggestionSupport`: `suggest_data_types`, `suggest_specific_data_types`, `suggest_substitute_types`; `ColumnTypeSuggestionSupport`: `suggest_column_types`, `suggest_specific_column_types`; `DataAdapterSuggestionSupport`: `suggest_data_adapters`, `suggest_specific_data_adapters` —**3 protocols, 7 methods** | `DataTypeSuggestion`, `SpecificDataTypeSuggestion`, `SubstituteTypeSuggestion`, `ColumnTypeSuggestion`, `SpecificColumnTypeSuggestion`, `DataAdapterSuggestion`, `SpecificDataAdapterSuggestion` |
| Functions | `FunctionSuggestionSupport.suggest_functions`; `StringConcatenationSuggestionSupport.suggest_string_concatenation` —**2 methods** | `FunctionSuggestion`, `StringConcatenationSuggestion` |
| Generated key | `GeneratedKeySuggestionSupport.suggest_generated_key` | `GeneratedKeyRequest` / `GeneratedKeySuggestion` |
| DML write-back | `DMLReturningSuggestionSupport.suggest_dml_returning` —**1 method** | `DMLReturningRequest` / `DMLReturningSuggestion` |
| Partition DDL | `suggest_partition_<operation>` for every `PartitionOperation` (build, add, drop, truncate, detach, attach, exchange, split, merge, coalesce, remove_partitioning, move, analyze, check, optimize, rebuild, repair, retention, table_drop, and the `sub_*` variants) —**one protocol and one method per operation** | `Partition<Operation>Request` / `Partition<Operation>Suggestion`, one pair per operation |
| Table lifecycle | `suggest_create_table`, `suggest_drop_table`, `suggest_alter_<operation>`, `suggest_table_reshape`, `suggest_table_swap`, `suggest_data_copy` —**one request per method** | `CreateTableRequest` / `DropTableRequest` / `Alter<Operation>Request` / `TableReshapeRequest` / `TableSwapRequest` / `DataCopyRequest` and their answers |
| Migration change points | `suggest_column_reorder`, `suggest_table_index_change`, `suggest_table_constraint_change`, `suggest_partition_scheme_change` —**4 methods** | `ColumnReorderSuggestion`, `TableIndexChangeSuggestion`, `TableConstraintChangeSuggestion`, `PartitionSchemeChangeSuggestion` |
| Efficiency advice | `suggest_batch_limits`, `suggest_explain_format`, `suggest_index_types`, `suggest_isolation_levels` —**4 methods** | `BatchLimitsSuggestion`, `ExplainFormatSuggestion`, `IndexTypeSuggestion`, `IsolationLevelsSuggestion` |
| Table-level options | `suggest_create_table_layout`, `suggest_storage_engine`, `suggest_text_encoding` —**3 methods** | `CreateTableLayoutSuggestion`, `StorageEngineSuggestion`, `TextEncodingSuggestion` |

The first four families shape what a statement *is*; the rest answer what to do
with a particular engine. The rest of this page explains how the answers fit
together. The type and write-back contracts have their own pages; this page
covers the shared model, the generated-key answer, the partition and
change-point vocabularies, and the efficiency advice.

## Three chains that must agree

A suggestion is only useful if the server agrees with it. The data-shaped
families form three end-to-end chains:

### 1. Data types: three tables →CREATE TABLE →bind and read back

A bare Python field is resolved through three answers:

1. **column class** —which operations `Model.c.<field>` offers
   (`suggest_column_types()`);
2. **DDL declaration** —what the column is created as
   (`suggest_data_types()`, then `suggest_specific_data_types()` for a
   backend's own value classes);
3. **adapter** —how the value is converted at the driver boundary
   (`suggest_data_adapters()`, then `suggest_specific_data_adapters()`).

The three tables describe one value. A field written through the suggested
adapter must read back equal, and the declaration in the table must be the one
the server actually stored.

### 2. Generated key: suggestion →CREATE TABLE →read-back plan

`suggest_generated_key` names the mechanism, the rendered clause or storage type,
and whether the requested options survive. A column carries that mechanism:
`column_parts(dialect, IntegerType(dialect))` returns the storage type together
with the attributes a `ColumnDefinition` accepts, so the `CREATE TABLE` a
migration composes is the table the backend answered for. The DML suggestion then
chooses a read-back route for the same key. An answer that is `actionable` but
whose read-back plan is `NONE` is a deliberate, reported split —not a promise that
the value can be returned.

### 3. Function and concatenation →typed columns →execution

`suggest_string_concatenation()` says how this dialect concatenates text:
a function name, or `None` for the `||` operator. When it names a function, that
name must be in `suggest_functions()`. The rendered expression then runs over
columns resolved by the type tables, and the result is read back through the
adapter table.

## The generated-key question

`suggest_generated_key(request)` is the only generated-key answer at the DDL
layer. The older one-argument `suggest_generated_value(default_type)` is retired
and has no fallback: a dialect either implements this protocol, or `column_parts`
keeps the caller's plain storage type and adds no attribute. An `UNSUPPORTED`
answer — and a `SEQUENCE` answer, which a column definition cannot create — makes
`column_parts` raise `UnsupportedFeatureError` instead of adding a clause the
engine does not have.

Here is the whole path for an integer key, from the suggestion to the statement
a migration applies (`dialect` is any dialect that implements the protocol):

```python
from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.suggestion import column_parts

# The dialect answers "how does this engine declare and supply a key?".
id_type, id_attributes = column_parts(dialect, IntegerType(dialect))

create_users = CreateTableStatement(
    dialect,
    Table(dialect, "users"),
    [
        ColumnDefinition(
            dialect,
            "id",
            id_type,
            constraints=[
                ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))
            ],
            attributes=id_attributes,
        ),
        ColumnDefinition(
            dialect,
            "name",
            TextType(dialect),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))
            ],
        ),
    ],
)

sql, params = create_users.to_sql()   # preview / dry run
```

Commit the statement, not the string: `ctx.apply(create_users)` in a
`@migration` function renders it for `--dry-run` and executes it for real, and
execution outside a migration goes through
`backend.execute(*create_users.to_sql(), options=ExecutionOptions(stmt_type=StatementType.DDL))`
— see [Migrations](../migration/README.md).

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

When the model declared `IdentityAttribute` explicitly, each requested option the
dialect refuses is recorded in the answer's `options`, with the dialect's reason.
`accepted_option_values` turns the survivors into clause keyword arguments; a
refused option is dropped rather than rewritten. A key inferred from `Optional[int]`
degrades to a plain column instead, so shared fixtures can use the same model on
backends without an identity mechanism.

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

`state` is the shared value vocabulary: `valued` for a non-empty
catalogue, `absent` for an empty one. A backend that publishes no
catalogue at all is a structural skip in the resolution
(`implemented=False`), never a value state.

The concatenation answer is a separate, single-value suggestion:
`StringConcatenationSuggestion(mechanism=..., function=...)`.
`mechanism=OPERATOR` (with no function) means the dialect concatenates
with `||`; `mechanism=FUNCTION` names a function that must also be in
the catalogue above.

## Table lifecycle vocabulary

A table is a graph, not only a set of columns. The lifecycle requests describe
the same graph at three moments:

| Object kind | CREATE request | DROP request | ALTER request |
|---|---|---|---|
| table | `table`, `table_kind` | `table`, modifiers | `AlterRenameTableRequest`, `AlterTableOptionsRequest` |
| column | `columns` (`ColumnShape`) | —| `AlterAddColumnRequest`, `AlterDropColumnRequest`, `AlterRenameColumnRequest`, `AlterModifyColumnRequest`, `AlterReorderColumnRequest` |
| primary key | `primary_key` (`PrimaryKeyShape`) | —| `AlterAddPrimaryKeyRequest`, `AlterDropPrimaryKeyRequest` |
| index | `indexes` (`IndexShape`, with `declaration`) | —| `AlterAddIndexRequest`, `AlterDropIndexRequest`, `AlterRenameIndexRequest` |
| constraint | `constraints` (`ConstraintShape`: kind, name, columns, references, declaration) | `inbound_foreign_keys` for dependents | `AlterAddConstraintRequest`, `AlterDropConstraintRequest`, `AlterRenameConstraintRequest` |
| comment | `comments` (`CommentShape`, with text) | —| `AlterCommentRequest` |
| sequence | `generated_key` (`GeneratedKeyRequest`) | `owned_sequences` / `external_sequences` | `AlterCreateSequenceRequest`, `AlterDropSequenceRequest`, `AlterAlterSequenceRequest` |
| partition | `partition` (a `PartitionRequestBase`) | `partitioned` flag | `AlterPartitionRequest` (`change` is a `PartitionRequestBase`) |
| table options | `table_options`, `storage`, `tablespace`, `inherits`, `if_not_exists` | —| `AlterTableOptionsRequest` |

The answer is an ordered plan, never a flat guess. A per-operation ALTER answer that
satisfies the request carries its complete expression chain in `statements`
(`VALUED`); a step without its own statement is not executable, and `ABSORBED`
means the change is already carried by another supplied expression —it never
asks a later layer to build one. DROP answers `VALUED` with a ready `statements`
chain. A refusal is `ABSENT` and names at least one `ChangePointFallback`
member plus a `reason`.

`TableStepRole` names the CREATE/DROP positions (`GENERATED_KEY_OBJECT`,
`TABLE`, `PARTITION_CHILD`, `INDEX`, `COMMENT`, `CONSTRAINT`,
`DEPENDENT_CONSTRAINT`, `SEQUENCE`). `AlterStepRole` names the ALTER positions
(`DROP_DEPENDENT_CONSTRAINT`, `DROP_CONSTRAINT`, `DROP_INDEX`, `DROP_COLUMN`,
`MODIFY_COLUMN`, `ADD_COLUMN`, `RENAME_COLUMN`, `REORDER_COLUMN`, `ADD_INDEX`,
`ADD_CONSTRAINT`, `COMMENT`, `SEQUENCE_CREATE`, `SEQUENCE_DROP`,
`PARTITION_CHANGE`, `RENAME_TABLE`, `TABLE_OPTIONS`, `REBUILD`). A backend that
cannot apply the change in place answers with a `TableRebuildPlan` under the
`REBUILD` route instead of inventing an in-place statement.

`failure_policy` and `advisories` are shared with the CREATE/DROP pair: a chain
that cannot roll back is `STOP_AND_REPORT`, never `ATOMIC`.

A schema change that needs data movement (a NOT NULL backfill, a narrowing type
change, a rebuild copy) carries `requires_data` and, when the backend can render
it, a `TableRebuildPlan` with its `DataMovePlan`. `requires_data` without that plan is incomplete: the caller
must not run the DDL as if the rows were already handled. Data movement is
deliberately a separate vocabulary (`DataMoveRole`: copy, backfill, transform,
validate, cleanup, archive) with its own batching, idempotency and restart
semantics; the reshape protocols below are the executable route.

## Table reshape vocabulary

A structural rewrite that in-place ALTER cannot express —or a table split or
merge —is answered by three protocols, never by one mixed method:

| Protocol | Question |
|---|---|
| `TableReshapeSuggestionSupport.suggest_table_reshape` | Which route, and what does each phase execute? |
| `TableSwapSuggestionSupport.suggest_table_swap` | How do the old and staging names swap, and what window opens? |
| `DataCopySuggestionSupport.suggest_data_copy` | How do rows move, with what batch key and identity policy? |

`TableReshapeRequest` fixes the cardinality through `ReshapeMode`:
`RESHAPE` is one source to one target, `SPLIT` one source to several targets,
`MERGE` several sources to one target. `sources` and `targets` are the final
table names; `staging_names` are the shadow names; `target_declarations` are
full `CreateTableStatement` expressions per target, so the staging table keeps
exact columns, keys and constraints.

A valued answer carries `swaps` and `copies` tuples (one swap per target, one
copy per source/target pair) and has every reported step's statement. A
`NATIVE` route instead carries an actionable `NativeRebuildPlan`; a shadow,
partition-exchange or split-merge route must carry actionable swaps and copies.
A refusal is `ABSENT`, empty, with a reason and alternatives. Online copy is
refused unless a backend publishes a real change-capture route.

`TableSwapRequest` distinguishes a replace (`table` plus `backup_name`) from
making a new staging table visible under a new name (`final_name`, no backup).
`TableSwapSuggestion.strategy` is one of `ATOMIC_MULTI_RENAME`,
`TRANSACTIONAL_RENAMES`, `SWAP_WITH`, `SEQUENTIAL_WINDOW`, `NATIVE` or
`UNSUPPORTED`; the answer reports `atomic`, `window` and rollback statements.

`DataCopySuggestion` routes `INSERT_SELECT`, `PARTITION_EXCHANGE`,
`PARTITION_ATTACH` or `NATIVE`. An `INSERT_SELECT` answer names the `chunk_key`
and batch limit; the ActiveRecord layer builds the batches as generic DML, so
batching, restart and idempotency stay in one place. Exchange, attach and native
answers carry their own `copy_statements`. The per-backend route matrix and
refusal notes are on [Table reshape across backends](table-reshape.md).

## Partition DDL vocabulary

Every partition-maintenance intent has its own request class, its own protocol
and its own answer class. `PartitionOperation` is the closed vocabulary of
intents (`BUILD`, `ADD`, `DROP`, `TRUNCATE`, `DETACH`, `ATTACH`, `EXCHANGE`,
`SPLIT`, `MERGE`, `COALESCE`, `REMOVE_PARTITIONING`, `MOVE`, `ANALYZE`,
`CHECK`, `OPTIMIZE`, `REBUILD`, `REPAIR`, `RETENTION`, `TABLE_DROP`, and the
`SUB_*` variants). The request class is named after the operation
(`PartitionBuildRequest`, `PartitionAddRequest`, ...); it declares only the
fields its operation reads, and `request.operation` is the class's identity,
not a writable field.

`PartitionRequestBase` supplies the common shape:

| Field | Meaning |
|---|---|
| `strategy` | The `PartitionStrategy` the declaration uses |
| `requested` | The `PartitionProperty` values to report; empty means the operation's default set |
| `table` | The table expression the operation addresses |

Every closed set in a request and its answer is an enum:

| Enum | Where |
|---|---|
| `PartitionStrategy` | `request.strategy` (RANGE, RANGE COLUMNS, LIST, LIST COLUMNS, HASH, LINEAR HASH, KEY, LINEAR KEY, INTERVAL, REFERENCE, EXPRESSION) |
| `PartitionKeyForm` | what the keys address: an expression, a column, or a tuple |
| `PartitionOperation` | the intent, both on the request and in `answer.alternatives` |
| `PartitionProperty` | the properties a request may ask to have reported |
| `PartitionMoveTarget` | where a partition's storage moves to |
| `SuggestionAnswerStatus` / `SuggestionValueState` | the shared vocabulary every partition value reports: `satisfied` / `refused` and `valued` / `absorbed` / `absent` (a structural skip is a resolution, not a value state) |

A request also carries `subpartition`, `interval`, `cluster_keys` and `source`
when its operation reads them, so a dialect can express nested partitioning,
interval bounds, BigQuery clustering and Oracle reference constraints without
duck-typed plan objects:

```python
from rhosocial.activerecord.backend.suggestion import (
    PartitionBuildRequest,
    PartitionStrategy,
    PartitionSubpartition,
)

request = PartitionBuildRequest(
    strategy=PartitionStrategy.RANGE,
    keys=("created_at",),
    definitions=(...),
    subpartition=PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2),
)
answer = dialect.suggest_partition_build(request)
```

Every answer is the operation's own value type (`PartitionBuildSuggestion`,
`PartitionAddSuggestion`, ...). It reports `status` (`satisfied` / `refused`)
and `state` (`valued` / `absorbed` / `absent`), plus `operations` (the
expression chain to apply when valued), `alternatives` (a tuple of
`PartitionOperation` members the caller may try instead), and
`property_reports` (one `SuggestionPropertyReport` per requested property,
with `honoured` and an optional `reason`). A refused answer is always
`absent`, names at least one alternative, and never carries operations; these
states are never collapsed into one another.

## Migration change points

A schema change between two model declarations resolves into four decision
points, each one suggestion:

| Point | Label | Answers |
|---|---|---|
| Column reorder | `column_reorder` | `suggest_column_reorder` |
| Table index change | `table_index_change` | `suggest_table_index_change` |
| Table constraint change | `table_constraint_change` | `suggest_table_constraint_change` |
| Partition scheme change | `partition_scheme_change` | `suggest_partition_scheme_change` |

Each point carries the same tri-state answer as the partition verbs: a tuple of
*existing* expression instances (a chain this backend supports —apply it),
`False` (the backend cannot address the change automatically) with `reason` and
`alternatives`, or `None` (no action, or no protocol answer). A backend that
does not implement the protocol is structurally absent, not explicitly
unsupported —the consumer treats "no protocol" and "answered `False`" as
different reports.

`alternatives` is a closed vocabulary, `ChangePointFallback` —the *kind* of
route that remains, never the words for it:

| Member | Meaning |
|---|---|
| `MIGRATION` | Take the change outside this statement (a migration step, its own statement, a named object addressed directly) |
| `SEPARATE_STATEMENT` | The engine wants it as a separate statement of its own |
| `REBUILD` | Rebuild the object with the target shape |
| `SUPPLY_FIELD` | The request is missing a named fact (table name, index name, constraint name, ...) |
| `SUPPLY_DECLARATION` | Supply the live declaration the change point could not resolve on its own |
| `OTHER_CLAUSE` | The engine offers a different clause for the same intent |
| `AUTHORISED_PLAN` | An explicitly authorised plan is required before the change is taken |

The human-readable wording stays in `reason`; a member is a `str`-Enum, so a
historical string comparison keeps working underneath the closed type. The
partition *scheme change* point belongs to this family (its `alternatives` is
`ChangePointFallback`); the partition *lifecycle* operations stay on
`PartitionOperation`, one section above.

The consumer of these answers is the migration that owns the statements: it asks
the backend (`suggest_create_table`, `suggest_alter_<operation>`, the change
points above), receives either the expression instances it may apply or a
reported refusal carrying `reason` and `alternatives`, and composes them into the
statement that runs. A refusal is a result the caller reports, never a silently
skipped table or a rewritten request.

## Efficiency advice

Efficiency advice is a suggestion, not a command. The ActiveRecord layer
executes *by* the suggestion; when a necessary parameter is missing it warns
and executes unoptimized. It never blocks the operation, never rewrites the
caller's code, never reads live database state, and never runs `EXPLAIN` to
check whether the advice held.

| Family | Value | How the caller layer uses it |
|---|---|---|
| Batch limits | `BatchLimitsSuggestion` (`max_rows`, `max_parameters`, `max_sql_length`, `default_rows`) | The bulk path asks `rows_per_batch(parameters_per_row)` for the largest safe statement and `default_batch_size(fallback)` when the caller names none. `None` means no static limit; an answer of `0` means a single row already exceeds the parameter budget, so the caller refuses rather than sending a statement that cannot fit. A declared ceiling must be one a statement can actually be sent with, not the server's documented maximum. |
| Explain format | `ExplainFormatSuggestion` (`format`, `reason`) | `ExplainOptions.resolve` fills the format from the dialect's recommendation only when the caller named none *and* the per-format capability switch allows it. An explicit `format` / `format_name` always wins; a structurally absent probe keeps the historical "no FORMAT clause" behaviour. |
| Index types | `IndexTypeSuggestion` (`types`, `type`, `alternatives`, `reason`) | A collection, like the function catalogue: `verdict(name)` answers `listed` / `unlisted` / `absent`, so "this backend has no set" is distinguishable from "the set exists and the member is absent". |
| Isolation levels | `IsolationLevelsSuggestion` (`levels`, `level`, `alternatives`, `reason`) | A collection with the same three verdicts. The transaction manager applies it as a capability question: a level that is not `listed` raises `UnsupportedIsolationLevelError`, and a dialect without the probe keeps the historical no-validation behaviour. This one gates rather than optimizes. |

Introspection scopes are deliberately *not* a suggestion: the catalogue is
derived from the per-scope capability switches
(`backend.introspection.introspection_scopes`), which is the same answer without
a second place to drift.

The third batch dimension, `max_sql_length`, is measured in **characters of
rendered SQL** and is checked at the execution boundary and nowhere earlier --
the expression dialect system never renders SQL, so the length is unknowable
while expressions are built. `backend.execute` and `backend.execute_many`
(and the batch paths that bypass them) compare the bound parameter count and
the rendered length against what the backend declares and warn once, naming
both dimensions and that the statement runs as given: `StatementScaleWarning`
never refuses, and a dimension the backend did not declare never fires it.
That is what catches the literal IN list, which binds no parameter and so is
invisible to the count dimensions while its rendered text is enormous.

The table-level options complete the picture: `suggest_create_table_layout`
(one inlined `CREATE TABLE` versus separate statements) is a policy the caller
applies when it composes the statements; a `state` of `"absent"` with
alternatives and a `reason` is a reported refusal, not a silently skipped table.
`suggest_storage_engine` and `suggest_text_encoding` report the engine this
dialect recommends, with the same `reason` field for the human wording.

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

`UseSqlType` reaches a little further than the DDL when it names a JSON-family
type (`JsonType`, `JsonBType`, or a backend subclass of either): a `list` or
`dict` field carrying such a declaration selects the backend's JSON data
adapter instead of the adapter suggested for the Python annotation alone. That
is what lets a JSON column hold a Python list -- the array adapter a backend
suggests for a `list` annotation would otherwise receive the value and store an
array literal where a JSON document belongs. Every other `UseSqlType`
declaration leaves value conversion untouched, and an explicit `UseAdapter`
still wins over both.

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
| SG-02 | Arity: zero-parameter lookup or exactly one annotated request value object (each partition operation takes its own `Partition<Operation>Request`) |
| SG-03 | No `context` / `ctx` parameter —context belongs in a frozen request object |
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

- [type suggestions](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/backend/suggestion/data_types/test_data_type_suggestion_contract.py)
  —framework keys answered, renderable declarations, fresh tables, module placement;
- [DML returning](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/backend/suggestion/dml_returning/test_returning_contract.py)
  —writable/read-back policy, follow-up plans, scopes.

The four data-shaped families are then exercised together from
`feature/backend/suggestion/scenarios/` (bridged in this repository under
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

- [Data Types](expression/types.md) —the type three-table contract and `FRAMEWORK_PYTHON_TYPES`
- [DML Write-Back](dml_returning.md) —the read-back plan and the identity/sequence matrix
- [Modeling: Model DDL Declarations](../modeling/ddl_source.md) —how declarations reach the dialect
- [Custom Backend](custom_backend.md) —where a backend implements its suggestions
- [Executable example](../../examples/chapter_03_modeling/suggestion_resolution.py) —type triad, generated key, concatenation, and an explicit override on SQLite
