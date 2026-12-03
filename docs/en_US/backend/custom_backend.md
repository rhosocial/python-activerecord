# Custom Backend

To support a new database (e.g., PostgreSQL, MySQL), you need to:

1.  **Inherit `SQLDialectBase`**: Define the SQL syntax specific to that database (quote style, type mapping).
2.  **Inherit `StorageBackend`**: Implement low-level I/O operations such as `connect`, `execute`, `fetch`, `introspect_and_adapt`.

## Backend Self-Adaptation (introspect_and_adapt)

The `introspect_and_adapt()` method is key to achieving sync/async symmetry in backend implementations. It's called automatically during model configuration to ensure the backend adapts to the actual database server version:

1. **Connect to the database** (if not already connected)
2. **Query the actual server version**
3. **Re-initialize dialect and type adapters** to match the actual version

For example, MySQL 5.6 doesn't support JSON type, while MySQL 8.0 does. With `introspect_and_adapt()`, the backend can query the actual version and adjust its feature support accordingly.

For backends that don't need version-specific adaptation (e.g., SQLite, Dummy), this can be implemented as a no-op.

### Version Detection Behavior

The `get_server_version()` method is responsible for retrieving the database server version. **Important Change**: When version detection fails, this method raises an `OperationalError` exception instead of returning a default value.

```python
from rhosocial.activerecord.backend.errors import OperationalError

try:
    version = backend.get_server_version()
except OperationalError as e:
    # Version detection failed, handle the error
    print(f"Unable to get database version: {e}")
```

This design ensures that issues are detected early rather than being masked. Returning a default version number could lead to:
- Subsequent operations on unsupported database versions
- Hard-to-track subtle errors
- Poor user experience

When implementing a custom backend, please ensure:
1. Version detection logic is robust enough
2. Meaningful error messages are provided
3. Consider the impact of connection state on version detection

## Connection Configuration Classes

In addition to the dialect and backend I/O implementation, a backend usually needs a **connection configuration class** (`*ConnectionConfig`) describing the parameters required to establish a database connection. Config classes work together with the backend: a model binds them via `.configure(config, backend)`.

### Config Class Architecture

Connection configuration follows the same "generic / backend-specific" layering as the expression system:

1. **Generic base `ConnectionConfig`** (`backend/config.py`): contains only the truly universal minimal parameter set (`host`, `port`, `database`, `username`/`password`, `options`). It is the base class of all backend configs.
2. **Generic capability Mixins**: the core package provides reusable capability mixins that backends compose as needed:
   - `BasicConnectionMixin` — basic connection parameters
   - `ConnectionPoolMixin` — connection pool options (`pool_size`, `pool_timeout`, `pool_pre_ping`, etc.)
   - `SSLMixin` — SSL/TLS options
   - `CharsetMixin` — character set and collation
   - `TimezoneMixin` — timezone handling
   - `VersionMixin` — version information
   - `LoggingMixin` — logging options
3. **Backend-specific config class**: the backend inherits `ConnectionConfig`, mixes in the Mixins it needs, and adds database-private parameters on top.

```python
from typing import Optional

from rhosocial.activerecord.backend.config import (
    CharsetMixin,
    ConnectionConfig,
    ConnectionPoolMixin,
    LoggingMixin,
    SSLMixin,
    TimezoneMixin,
    VersionMixin,
)

class MySQLConnectionConfig(
    ConnectionConfig,
    ConnectionPoolMixin, SSLMixin, CharsetMixin,
    TimezoneMixin, VersionMixin, LoggingMixin,
):
    auth_plugin: Optional[str] = None   # MySQL-specific parameter
    autocommit: bool = True
    ...
```

### Config Class Protocols

Like dialect protocols, config capabilities are declared via protocols for capability detection and type checking:

| Protocol | Corresponding Mixin | Description |
|----------|---------------------|-------------|
| `BasicConnectionProtocol` | `BasicConnectionMixin` | Basic connection parameters |
| `ConnectionPoolProtocol` | `ConnectionPoolMixin` | Connection pool options |
| `SSLProtocol` | `SSLMixin` | SSL/TLS options |
| `CharsetProtocol` | `CharsetMixin` | Character set and encoding |
| `TimezoneProtocol` | `TimezoneMixin` | Timezone options |
| `VersionProtocol` | `VersionMixin` | Version information |
| `LoggingProtocol` | `LoggingMixin` | Logging options |

### Common Config Interface

All config classes (via `ConfigProtocol` / `BaseConfig`) provide three core methods:

```python
config = MySQLConnectionConfig(host="db.example.com", database="shop")

# 1. Convert to dict (excludes None; useful for passing params or debugging; note: contains plaintext password)
params = config.to_dict()

# 2. Clone and modify (returns a new instance, original unchanged)
dev_config = config.clone(database="shop_dev")

# 3. Create from environment variables (prefix + uppercase field name, e.g. MYSQL_HOST)
config = MySQLConnectionConfig.from_env(prefix="MYSQL_")
```

### Backend-Specific Config Class Examples

| Backend | Config class | Notable parameters |
|---------|--------------|--------------------|
| SQLite | `SQLiteConnectionConfig` | `database` (default in-memory), PRAGMA parameters, `uri`, `cached_statements`, `autocommit` |
| MySQL | `MySQLConnectionConfig` | `auth_plugin`, `init_command`, `use_pure`, `get_warnings` |
| PostgreSQL | `PostgresConnectionConfig` | connection parameters, type adapter options |

SQLite also provides convenience subclasses: `SQLiteInMemoryConfig` (in-memory database) and `SQLiteTempFileConfig` (temporary file database).

### Usage Example

```python
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.model import ActiveRecord

# Build a config and bind it to the model
config = SQLiteConnectionConfig(database=":memory:")
ActiveRecord.configure(config, SQLiteBackend)

# Backend-specific subclass
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteInMemoryConfig
ActiveRecord.configure(SQLiteInMemoryConfig(), SQLiteBackend)
```

> **Note**: the dict returned by `to_dict()` contains the `password` field in plaintext. Do **not** log it or serialize it to insecure destinations.

## Reference Implementations

We recommend referring to the existing implementations in `src/rhosocial/activerecord/backend/impl/`:

*   **`dummy`**: A full-featured backend for testing SQL generation without a real database. It demonstrates how to implement **all** supported protocols using standard mixins.
*   **`sqlite`**: A real-world implementation that handles version-specific feature support (e.g., checking SQLite version for CTE support).

## Protocol-Based Dialect System

The dialect system relies heavily on **Protocols** defined in `src/rhosocial/activerecord/backend/dialect/protocols.py`. These protocols (e.g., `WindowFunctionSupport`, `CTESupport`) define the capabilities of a database.

### The Dummy Dialect: A Complete Example

The `DummyDialect` (`src/rhosocial/activerecord/backend/impl/dummy/dialect.py`) is a great learning resource because it supports **all protocols except introspection** (introspection requires a real database connection, which Dummy doesn't provide).

> **Note**: "Dummy" refers to a logical database for testing, not a specific database product like MySQL or PostgreSQL. Therefore, introspection protocols (which query actual database metadata) are not applicable to Dummy.

Notice how it simply mixes in standard implementations:

```python
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.dialect.mixins import CTEMixin, WindowFunctionMixin
from rhosocial.activerecord.backend.dialect.protocols import (
    AdvancedGroupingSupport,
    CTESupport,
    WindowFunctionSupport,
)

class DummyDialect(
    SQLDialectBase,
    # Standard implementations via Mixins
    WindowFunctionMixin, CTEMixin,
    # Protocol definitions for type checking
    WindowFunctionSupport, CTESupport, AdvancedGroupingSupport,
):
    # Feature flags
    def supports_window_functions(self) -> bool:
        return True

    def supports_basic_cte(self) -> bool:
        return True
```

### Implementation Strategy

When implementing a custom dialect (e.g., for MySQL or PostgreSQL), follow this strategy:

1.  **Check the Base Protocol**: Look at `src/rhosocial/activerecord/backend/dialect/protocols.py` to see what methods a feature requires.
2.  **Evaluate Default Implementation**: Check `src/rhosocial/activerecord/backend/dialect/mixins.py` (or the base class). The base implementation is often sufficient for standard SQL.
3.  **Mixin if Compatible**: If the standard SQL behavior works for your database, just inherit the corresponding `Mixin` (e.g., `WindowFunctionMixin`) and set the feature flag to `True`.
4.  **Custom Implementation Only When Necessary**: If your database uses non-standard syntax, ONLY THEN should you implement the protocol methods manually.

### Protocol Naming Principles

When implementing protocols for your custom backend, follow these principles:

#### 1. Generic Protocols Use No Backend Prefix

Generic protocols (e.g., `WindowFunctionSupport`, `TableSupport`, `IndexSupport`) are defined in `rhosocial.activerecord.backend.dialect.protocols` and **should not include any backend-specific prefix**.

```python
from typing import Protocol

# ✅ Correct: Generic protocol
class WindowFunctionSupport(Protocol):
    def supports_window_functions(self) -> bool: ...

# ❌ Wrong: Has backend prefix
class MySQLWindowFunctionSupport(Protocol): ...
```

#### 2. Backend-Specific Protocols Must Have Prefix

Backend-specific protocols must include the backend name as a prefix (e.g., `PostgresPartitionSupport`, `MySQLFullTextSearchSupport`).

```python
from typing import Protocol

# ✅ Correct: Backend-specific protocol has prefix
class PostgresPartitionSupport(Protocol): ...

# ❌ Wrong: Missing prefix
class PartitionSupport(Protocol): ...
```

#### 3. Priority: Generic First, Then Backend-Specific

**If a generic protocol already defines an interface that meets your needs, use the generic protocol.** Only define backend-specific interfaces when the generic protocol doesn't cover your database's specific syntax.

```python
# Example: MySQL Full-text Search
# The generic FulltextIndexSupport protocol already defines supports_fulltext_index
from typing import Protocol

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.dialect.protocols import FulltextIndexSupport

# ✅ Use generic protocol and just set the version check
class MySQLDialect(
    SQLDialectBase,
    FulltextIndexSupport,  # Already has supports_fulltext_index
):
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

# Only create MySQLFullTextSearchSupport for MySQL-specific interfaces:
# - format_match_against() - MySQL MATCH...AGAINST syntax
# - format_fulltext_index_options() - WITH PARSER, etc.
class MySQLFullTextSearchSupport(Protocol):
    def format_match_against(self, expr) -> tuple: ...  # MySQL-specific
    def format_fulltext_index_options(self, expr) -> tuple: ...  # MySQL-specific
```

This principle ensures:
- **No Interface Duplication**: Each interface is defined only once
- **Clear Responsibilities**: Generic protocols cover standard SQL, backend-specific ones cover deviations
- **Maintainability**: Changes to standard SQL only need to happen in one place

#### 4. Backend-Specific Options Belong to the Formatter

Three contracts answer three different questions, and they must not be mixed:

| Contract | Shape | Answers |
|---|---|---|
| support switch (`supports_*`) | no arguments, returns `bool` | whether this dialect can build the feature at all |
| validator (`validate_*`) | `(self, expr)`, returns `True` or raises | whether this particular node is legal for this dialect |
| formatter (`format_*`) | takes the node, plus any backend-specific options | how this one statement is spelled |

A validator is called **from the formatter**, before any spelling happens. Four
rules govern it:

1. The name starts with `validate_` and is **globally unique** — it answers one
   question for the whole framework, not one per backend.
2. The signature is `(self, expr)`. Annotate `expr` with the same concrete type
   as the `format_*` that calls it. It returns `True` on success or raises a
   validation error; it never returns `False` for the caller to interpret.
3. A validator does **one check only**. Keep the body to a single condition so
   cyclomatic complexity stays at one; a second rule gets a second validator.
4. The formatter calls it before rendering. A concrete backend that needs
   different rules overrides that same method; it does not introduce a
   second name for the same question.

These four rules apply to **every** `validate_*` with no exceptions. An existing
validator that returns a spelling or `None` must migrate: validation answers only
true/false; spelling belongs to `format_*`.

A switch that accepted options would answer a different question on each call, which breaks the rule that a dialect answers the same thing however often it is asked. Choices that vary per statement therefore live on the formatting interface:

```python
from typing import Any, Dict, Optional, Protocol, Tuple

class JSONSupport(Protocol):
    def supports_json_table(self) -> bool:
        """Whether this dialect can build JSON_TABLE at all."""
        ...

    def format_json_table_expression(
        self,
        expr,
        dialect_options: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, tuple]:
        """Format JSON_TABLE expression.

        Args:
            expr: JSONTableExpression instance
            dialect_options: Backend-specific spelling choices, e.g.:
                - MySQL: {'on_error': 'IGNORE'}
        """
        ...
```

**Usage in expression:**

```python
# Backend-specific options belong to the formatter, not to the capability
# probe and not to the expression node: JSONTableExpression takes the
# generic arguments only.
from rhosocial.activerecord.backend.expression.sources.query_sources import (
    JSONTableColumn,
    JSONTableExpression,
)

JSONTableExpression(
    dialect,
    json_column="json_data",
    path='$.addresses[*]',
    columns=[JSONTableColumn("id", "INTEGER", "$.id")],
    alias="addresses",
)
```

**Benefits:**
- **One answer per dialect**: a switch reports the same bool however often it is asked
- **One place for per-statement choices**: the formatter, whose output is exactly one statement
- **Consistent surface**: every switch has the same shape, so callers can enumerate them
- **No leaking of statement options into capability**: a capability answer never changes because a caller passed different options

After mixing in a protocol, verify the corresponding formatting methods. For example, if you mix in `WindowFunctionMixin`, check `format_window_specification` in the mixin/base class; the `OVER (...)` clause itself is assembled by `format_function_call`, which every function call goes through.

*   If your database follows standard SQL (e.g., `OVER (...)`), the default implementation works.
*   If it differs, override that specific method.

## RETURNING Clause Support (Important)

When saving new records (INSERT), the framework needs to retrieve the database-generated primary key value. This is a **capability**, and the dialect also publishes a **policy** that tells the write path which mechanism to use. See [DML Write-Back](dml_returning.md) for the full decision flow and Mermaid diagrams.

### Primary Key Retrieval Strategy

The write path does not pick a method from a priority list. It asks
`dialect.suggest_dml_returning(request)` and follows the returned
`DMLReturningSuggestion`:

| Mechanism | What the write path does |
|----------|--------------------------|
| `RETURNING` / `OUTPUT` / `RETURNING_INTO` | Request the key columns and read `result.data` |
| `LAST_INSERT_ID` | Read `result.last_insert_id` (single integer key only) |
| `FOLLOW_UP` | No immediate value; a caller/natural key is required for a later read |
| `NONE` | Writable, but the new record cannot be handed back |

The capability probes below still decide whether a statement may carry the
clause at all; a backend must implement both the capability and the suggestion.

### Backend Implementation Requirements

**If the database supports RETURNING clause** (e.g., PostgreSQL, SQLite 3.35+, MariaDB 10.5+ for INSERT/DELETE):

`ReturningMixin` composes three statement domains (`ReturningInsertMixin`,
`ReturningUpdateMixin`, `ReturningDeleteMixin`), and the generic `DMLMixin`
inherits it. A backend only overrides the `supports_returning_*()` probes for
the statement types it supports (and, optionally, the generic support switches
below); the corresponding `format_*_returning_clause()` formatters gate on
those probes.

```python
from rhosocial.activerecord.backend.dialect.mixins import DMLMixin
from rhosocial.activerecord.backend.dialect.protocols import ReturningSupport

class MyDialect(DMLMixin, ReturningSupport):
    def supports_returning_insert(self) -> bool:
        """Determine RETURNING support for INSERT based on database version."""
        return self.version >= (x, y, z)  # Replace with actual version
```

Then implement the insert-return policy next to the other suggestions:

```python
class MyDMLReturningSuggestionMixin:
    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return DMLReturningSuggestion(writable=False, mechanism=ReturningMechanism.NONE, ...)
        if self.supports_returning_insert():
            return DMLReturningSuggestion(
                writable=True,
                mechanism=ReturningMechanism.RETURNING,
                result=ReturningResult.ROW,
                columns=ReturningColumns.ANY,
                value_type=ReturningValueType.ANY,
                scope=ReturningScope.PER_ROW if request.bulk else ReturningScope.SINGLE,
                consistency=ReturningConsistency.NONE,
            )
        ...  # LAST_INSERT_ID / FOLLOW_UP / NONE
```

The suggestion mixin is composed into the dialect bases; a plain class is
enough (a runtime-checkable protocol is satisfied structurally, and inheriting
it would let the protocol's placeholder `__init__` swallow the dialect
constructor).

Optionally override the generic support switches to reflect dialect
limitations (all default optimistically):

| Switch | Default | Meaning |
|--------|---------|---------|
| `supports_returning_expressions()` | `True` | Non-column expressions (functions, arithmetic, CASE, ...) allowed |
| `supports_returning_alias()` | `True` | Clause-level `AS alias` allowed |
| `supports_returning_wildcard()` | `True` | `RETURNING *` allowed |
| `supports_returning_single_row()` | `False` | RETURNING is inherently single-row |
| `supports_returning_old_new()` | `False` | `OLD.<col>` / `NEW.<col>` references allowed |
| `supports_returning_into()` | `False` | `RETURNING ... INTO` / `OUTPUT ... INTO` allowed |

**If the database doesn't support RETURNING clause**:

- The suggestion may return `LAST_INSERT_ID` only when the key is a single,
  integer, database-generated column (`cursor.lastrowid` / `last_insert_id`).
- With a natural key or a caller-supplied key, `FOLLOW_UP` can promise a later
  read. It must carry a `FollowUpReadPlan` (timing, key source, columns, scope,
  consistency); ActiveRecord executes the SELECT with its query builder.
- For UPDATE, a follow-up reads after the write; for DELETE it reads before the
  write and answers `NONE` when no key or pre-read is available.
- `delete(keep_snapshot=True)` and `bulk_delete(records, keep_snapshot=True)`
  use a normal pre-read SELECT of every mapped column; they do not require the
  DELETE statement itself to support `RETURNING`.
- Otherwise return `NONE`: the row is writable, but the generated key cannot be
  read back. Do not leave the key silently `NULL`.

### Compatibility Matrix

| Database | RETURNING Support | Read-back note |
|----------|-------------------|----------------|
| SQLite | 3.35.0+ | `lastrowid` otherwise (single integer key) |
| PostgreSQL | 8.2+ | `RETURNING`; `SERIAL` family is sequence-backed |
| MySQL | No | `last_insert_id` only (single integer key) |
| MariaDB | 10.5+ INSERT/DELETE; 13.0+ UPDATE | `RETURNING` or `last_insert_id` |
| SQL Server | `OUTPUT` (not `RETURNING`) | `OUTPUT` result set; no `last_insert_id` |
| Oracle | `RETURNING INTO` | per-row output binds; no `last_insert_id` |
| Firebird | 3.0+ `RETURNING` | result set, not `INTO`; per-row read-back for bulk (backend loops) |
| Snowflake | No DML RETURNING | follow-up by key only; generated identity is not readable |
| ClickHouse | No | backend-generated integer key via `last_insert_id` |
| BigQuery | No | backend-generated integer key via `last_insert_id` |

> 💡 **AI Prompt Example**: "How do I implement RETURNING clause support in a custom backend? What are the limitations if RETURNING is not supported?"

## Testing and Protocol Support

The Rhosocial ActiveRecord test suite is designed to be protocol-aware. This means it automatically adapts to the capabilities of your backend:

*   **Automatic Test Selection**: The test runner checks your dialect's feature flags (e.g., `supports_window_functions()`).
*   **Skipping Unsupported Features**: If your dialect returns `False` for a specific feature, the corresponding tests are automatically skipped.
*   **Validation**: If your dialect returns `True` but fails to generate valid SQL for that feature, the tests will fail.

Therefore, it is crucial to accurately implement the `supports_*` methods in your dialect. Do not return `True` for features you haven't fully implemented or verified.

## Constraint Capability Detection

rhosocial-activerecord provides the `ConstraintSupport` protocol for detecting database capabilities regarding SQL standard constraint features.

### Supported Constraint Types

| Category | Feature | SQL Standard |
|----------|---------|--------------|
| Basic Constraints | PRIMARY KEY, UNIQUE, NOT NULL, CHECK, FOREIGN KEY | SQL-86/SQL-92 |
| FK Actions | ON DELETE, ON UPDATE | SQL-92 |
| Match Modes | MATCH {SIMPLE\|PARTIAL\|FULL} | SQL:1999 |
| Deferred Constraints | DEFERRABLE / INITIALLY DEFERRED/IMMEDIATE | SQL:1999 |
| Constraint Control | ENFORCED / NOT ENFORCED | SQL:2016 |
| ALTER TABLE | ADD CONSTRAINT, DROP CONSTRAINT | SQL-92 |

### Implementation Example

```python
from rhosocial.activerecord.backend.dialect.mixins import ConstraintMixin
from rhosocial.activerecord.backend.dialect.protocols import ConstraintSupport

class MyDialect(ConstraintMixin, ConstraintSupport):
    def supports_check_constraint(self) -> bool:
        """Determine CHECK constraint support based on database version"""
        return self.version >= (8, 0, 0)

    def supports_fk_match(self) -> bool:
        """SQLite doesn't support MATCH clause"""
        return False
```

### Usage Example

```python
if dialect.supports_check_constraint():
    # Can use CHECK constraint
    pass

if dialect.supports_add_constraint():
    # Can use ALTER TABLE ADD CONSTRAINT
    pass
```

### SQLite Specific Notes

SQLite doesn't support `ALTER TABLE ADD/DROP CONSTRAINT`, nor does it support `MATCH` clause, `DEFERRABLE` table constraints, and `ENFORCED/NOT ENFORCED` control. When implementing SQLite dialect, these methods should return `False`.

> 💡 **AI Prompt Example**: "How do I implement constraint capability detection in a custom backend? What are the differences in constraint support across databases?"

## Backend CLI Support

Backends can also serve as command-line tools by implementing a `__main__.py` module. This is useful for debugging, quick database access, or testing your implementation.

For example, the **SQLite** backend (`src/rhosocial/activerecord/backend/impl/sqlite/__main__.py`) can be executed directly:

```bash
# Run a SQL query against a database file
python -m rhosocial.activerecord.backend.impl.sqlite --db-file my.db "SELECT * FROM users"

# Execute a SQL script file
python -m rhosocial.activerecord.backend.impl.sqlite --db-file my.db -f schema.sql --executescript
```

## Backend-Specific Expressions and Protocols

When implementing a database backend, you may need to add support for database-specific SQL expressions that are not part of the SQL standard. This section describes the process of adding new expressions and their corresponding protocols.

### Expression-Protocol Relationship

There are two types of expressions in rhosocial-activerecord:

1. **通用表达式 (Generic Expressions)**: Defined in `src/rhosocial/activerecord/backend/expression/`, these work across all databases using standard SQL or dialect abstraction.

2. **后端特定表达式 (Backend-Specific Expressions)**: Defined in backend-specific `expression/` subdirectories (e.g., `mysql/expression/`), these implement database-specific functionality.

### The Protocol-Expression-Format Pattern

Each backend-specific feature typically follows this pattern:

```
Protocol (supports_* + validate_* + format_*)
    ↓
Expression (collects parameters, calls dialect.format_*)
    ↓
Dialect format implementation (calls validate_* first, then spells)
```

#### Example: MySQL MATCH...AGAINST

**Step 1: Define the Protocol** (`mysql/protocols.py`)

```python
from typing import Protocol, Tuple, runtime_checkable


@runtime_checkable
class FullTextSearchSupport(Protocol):
    def supports_fulltext_index(self) -> bool:
        """Whether FULLTEXT indexes are supported."""
        ...

    def format_match_against(
        self,
        expr: "MatchAgainstExpression",
    ) -> Tuple[str, tuple]:
        """Format MATCH...AGAINST expression."""
        ...
```

**Step 2: Define the Expression** (`mysql/expression/match_against.py`)

```python
from typing import List, Optional

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.expression import AliasableMixin, SQLValue
from rhosocial.activerecord.backend.expression.bases.mixins import ComparisonMixin


class MatchAgainstExpression(AliasableMixin, ComparisonMixin, SQLValue):
    def __init__(
        self,
        dialect: SQLDialectBase,
        columns: List[str],
        search_string: str,
        mode: Optional[str] = None,
    ):
        super().__init__(dialect)
        self.columns = columns
        self.search_string = search_string
        self.mode = mode

    @property
    def format_method(self) -> str:
        # Never override to_sql(): BaseExpression.to_sql() resolves this
        # name on the bound dialect and calls dialect.format_match_against(expr).
        return "format_match_against"
```

**Step 3: Implement the Protocol in Dialect** (`mysql/dialect.py`)

```python
from typing import Protocol, Tuple, runtime_checkable

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


@runtime_checkable
class FullTextSearchSupport(Protocol):
    def supports_fulltext_index(self) -> bool: ...

    def format_match_against(self, expr: "MatchAgainstExpression") -> Tuple[str, tuple]: ...


class MySQLDialect(
    SQLDialectBase,
    FullTextSearchSupport,  # Add protocol
):
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

    def format_match_against(
        self,
        expr: MatchAgainstExpression,
    ) -> Tuple[str, tuple]:
        cols_sql = ", ".join(self.format_identifier(c) for c in expr.columns)
        placeholder = self.get_parameter_placeholder()

        # Mode handling
        mode_map = {
            "NATURAL_LANGUAGE": "IN NATURAL LANGUAGE MODE",
            "BOOLEAN": "IN BOOLEAN MODE",
            "QUERY_EXPANSION": "IN NATURAL LANGUAGE MODE WITH QUERY EXPANSION",
        }
        mode_str = mode_map.get(expr.mode, "IN NATURAL LANGUAGE MODE")

        sql = f"MATCH({cols_sql}) AGAINST({placeholder} {mode_str})"
        return sql, (expr.search_string,)
```

**Step 4: Add Tests**

```python
def test_match_against_expression(self):
    dialect = MySQLDialect()
    dialect.version = (8, 0, 0)
    expr = MatchAgainstExpression(
        dialect,
        columns=['title', 'content'],
        search_string='database',
    )
    sql, params = expr.to_sql()
    assert 'MATCH' in sql
    assert 'AGAINST' in sql
    assert params == ('database',)
```

### When to Use This Pattern

Use this pattern when:

1. The feature is database-specific (not part of SQL standard)
2. The feature requires version-specific detection
3. Multipleformatting methods are needed (e.g., creating index + querying)
4. The expression needs to integrate with the query builder

### Separating Protocol Implementation into Mixins

For better organization, protocol implementations can be separated into individual mixin classes to avoid bloated dialect classes. This is the pattern used by MySQL:

**`mysql/mixins.py`** (Protocol Implementation)

```python
from typing import Tuple


class MySQLFullTextMixin:
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

    def supports_fulltext_parser(self) -> bool:
        return self.version_at_least((5, 1, 0))

    def format_match_against(
        self,
        expr: MatchAgainstExpression,
    ) -> Tuple[str, tuple]:
        # Implementation...
        return "", ()
```

**`mysql/dialect.py`** (Compose the Mixin)

```python
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


class MySQLDialect(
    SQLDialectBase,
    MySQLFullTextMixin,  # Separate mixin for organization
    FullTextSearchSupport,
):
    pass
```

Benefits:
- **Code Organization**: Related methods grouped together
- **Maintainability**: Easier to locate and modify specific features
- **Reusability**: Can be mixed into different dialects if needed

### Protocol Methods to Implement

| Method Type | Purpose |
|------------|---------|
| `supports_*` | Check if feature is supported (version-based) |
| `validate_*` | Check one property of the node; return `True` or raise |
| `format_*` | Generate SQL for the feature (calls `validate_*` first) |
| `format_create_*` | Generate CREATE statement (if applicable) |

### Mandatory Process: New Dialect Methods Must Follow Protocol → Mixin → Dialect

**Never add `format_*`, `validate_*` or `supports_*` methods directly to a dialect class.** Every new dialect method must follow this three-step process:

1. **Protocol**: Declare the interface signature (`supports_*`, `validate_*` where needed, `format_*`) in the corresponding Protocol class
2. **Mixin**: Provide a default implementation in the corresponding Mixin class (raise `UnsupportedFeatureError` for unsupported features, `supports_*` defaults to `False`, `validate_*` defaults to `True`)
3. **Dialect**: Mix in the Protocol + Mixin into the specific dialect class, overriding methods as needed

**Reason**: The inspect tool (`devtools/inspect`) relies on Protocols and Mixins to discover capability declarations and method signatures. Skipping any step causes the inspect tool to miss that method, making backend capabilities undetectable.

**Generic vs Backend-Specific**:

- **Generic features** (SQL standard or widely supported): Protocol and Mixin are defined in the core package `dialect/protocols.py` and `dialect/mixins.py`
- **Backend-specific features** (only supported by one database): Protocol and Mixin are defined in the backend package's own `protocols.py` and `mixins.py`, with naming that includes the backend prefix (e.g., `MySQLModifyColumnSupport`, `MySQLModifyColumnMixin`)

**Example**: Adding `MODIFY COLUMN` support for MySQL

```python
from typing import Protocol, Tuple, runtime_checkable


# Step 1: MySQL-specific Protocol (mysql/protocols.py)
@runtime_checkable
class MySQLModifyColumnSupport(Protocol):
    def supports_modify_column(self) -> bool: ...
    def format_modify_column_action(self, action) -> Tuple[str, tuple]: ...


# Step 2: MySQL-specific Mixin (mysql/mixins.py)
class MySQLModifyColumnMixin:
    def supports_modify_column(self) -> bool:
        return self.version_at_least((5, 0, 0))  # All MySQL 5.x+ support this

    def format_modify_column_action(self, action) -> Tuple[str, tuple]:
        col_sql, col_params = self.format_column_definition(action.column)
        sql = f"MODIFY COLUMN {col_sql}"
        if action.after_column:
            sql += f" AFTER {self.format_identifier(action.after_column)}"
        elif action.first:
            sql += " FIRST"
        return sql, col_params


# Step 3: MySQL dialect mixes in Protocol + Mixin (mysql/dialect.py)
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


class MySQLDialect(
    SQLDialectBase,
    MySQLModifyColumnMixin,
    MySQLModifyColumnSupport,
):
    pass  # Mixin already provides implementation, no override needed
```

> **Note**: The core package's `SQLDialectBase` (`base.py`) can provide a default implementation that raises `UnsupportedFeatureError`, ensuring that call paths like `AlterTableAction.to_sql()` don't crash due to a missing method. However, this **does not replace** the Protocol/Mixin steps — the default implementation is only a safety fallback. The actual interface declaration and capability detection must still go through Protocol/Mixin.
