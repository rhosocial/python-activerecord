# Chapter 3: Modeling Data

Models are the core of `rhosocial-activerecord`. They not only define the data structure but also encapsulate business logic, validation rules, and query capabilities.

This chapter details how to define powerful data models.

## Core Concepts

1. **Powered by Pydantic**: Models are essentially Pydantic `BaseModel`s, giving you robust data validation and serialization capabilities.
2. **Active Record Pattern**: Each model class corresponds to a database table, and each instance corresponds to a row.
3. **Type Safety**: With `FieldProxy`, we achieve type-safe querying in Python, avoiding hardcoded strings.

## Chapter Contents

- **[Fields & Proxies](fields.md)**
  - How to define model fields
  - Using `FieldProxy` for type-safe queries
  - Mapping legacy database columns (`UseColumn`)
- **[DDL Statements](ddl.md)**
  - Type-safe CREATE TABLE, DROP TABLE, ALTER TABLE
  - Index creation and management
  - Foreign key relationships
- **[DDL Views](ddl_views.md)**
  - CREATE VIEW, DROP VIEW
  - View with column aliases and OR REPLACE
  - Introspection for views
- **[ModelDDLDeclaration Declarations](ddl_source.md)**
  - The `ModelDDLDeclaration` protocol and `ModelDDLDeclarationMixin`
  - Collection rules for model declarations, field markers, and backend expressions
  - Return interfaces, ordering, error boundaries, and backend integration
- **[ModelDDLDeclaration Examples](ddl_source_examples.md)**
  - Default declarations and annotated fields
  - Core, backend-specific, and cross-backend expressions
  - Observed failures when a foreign expression is incompatible
- **[Mixins](mixins.md)**
  - Using built-in Mixins (`UUIDMixin`, `TimestampMixin`)
  - Creating custom Mixins for reusable logic
- **[Validation & Hooks](validation.md)**
  - Pydantic validators
  - Lifecycle hooks (`before_save`, `after_create`, etc.)
- **[Model Serialization](serialization.md)**
  - Converting models to/from JSON and dicts (`model_dump` / `model_validate`)
  - Field filtering and related-data serialization
- **[Best Practices](best_practices.md)**
  - Naming conventions
  - Field design principles
  - Organizing models in large projects
  - Version control and migrations
  - Performance optimization: when to add indexes
  - Multiple independent connections (subclass inheritance vs. shared field mixin)
- **[Thread Safety](concurrency.md)**
  - When and how to call `configure()` in web servers
  - SQLite single-connection constraints and multi-worker setup
  - Connection pool sizing for MySQL / PostgreSQL
- **[Configuration Management](configuration_management.md)**
  - Environment-based configuration (dev / test / prod)
  - Reading credentials from environment variables
  - Test isolation with in-memory SQLite
- **[Read-Only Models](readonly_models.md)**
  - `ReadOnlyMixin` and `ReadOnlyError` for analytics / read replicas
  - Which write paths are refused, and why reads are unaffected
- **[Keyless Models](keyless_models.md)**
  - `__primary_key__ = None` as a declared shape
  - `UnaddressableRecordError` and the `where(...).one()` alternative
- **[Batch Data Processing](batch_processing.md)**
  - Chunked reading to avoid OOM
  - Bulk inserts and avoiding the N+1 write trap
  - Transaction strategy for large batch jobs

## Example Code

Full example code for this chapter can be found at:
[docs/examples/chapter_03_modeling/basic_models.py](../../examples/chapter_03_modeling/basic_models.py)

Additional DDL examples:
- [docs/examples/chapter_03_modeling/ddl_basic.py](../../examples/chapter_03_modeling/ddl_basic.py) — Basic DDL operations
- [docs/examples/chapter_03_modeling/ddl_relationships.py](../../examples/chapter_03_modeling/ddl_relationships.py) — Tables with foreign keys
- [docs/examples/chapter_03_modeling/ddl_indexes.py](../../examples/chapter_03_modeling/ddl_indexes.py) — Index management
- [docs/examples/chapter_03_modeling/ddl_views.py](../../examples/chapter_03_modeling/ddl_views.py) — View creation and management

Suggestion resolution:
- [docs/examples/chapter_03_modeling/suggestion_resolution.py](../../examples/chapter_03_modeling/suggestion_resolution.py) — Type triad, generated key, concatenation suggestion, and an explicit override
