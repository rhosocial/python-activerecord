# Table of Contents

* [rhosocial-activerecord Documentation](README.md)

## Introduction

* [Overview](introduction/README.md)
* [AI-Assisted Development](introduction/ai_assistance.md)
* [Glossary](introduction/glossary.md)
* [Coming from Other Frameworks](introduction/coming_from_frameworks.md)
* [Philosophy](introduction/philosophy.md)
* [Key Features](introduction/key_features.md)
* [Technical Decision Guide](introduction/comparison.md)
* [Architecture](introduction/architecture.md)

### Competitor Analysis

* [Overview](introduction/competitor_analysis/README.md)
* [Django ORM](introduction/competitor_analysis/django_orm.md)
* [SQLAlchemy](introduction/competitor_analysis/sqlalchemy.md)
* [SQLModel](introduction/competitor_analysis/sqlmodel.md)
* [Peewee](introduction/competitor_analysis/peewee.md)
* [Tortoise ORM](introduction/competitor_analysis/tortoise_orm.md)
* [vs Prisma Client Python](introduction/competitor_analysis/prisma.md)
* [Summary](introduction/competitor_analysis/summary.md)
* [Distinguishing Features Not Found in Other ORMs](introduction/competitor_analysis/distinguishing_features.md)

## Getting Started

* [Overview](getting_started/README.md)
* [Installation](getting_started/installation.md)
* [Configuration](getting_started/configuration.md)
* [Quick Start](getting_started/quick_start.md)
* [First CRUD App](getting_started/first_crud.md)
* [Troubleshooting](getting_started/troubleshooting.md)

## Modeling Data

* [Overview](modeling/README.md)
* [Definition](modeling/definition.md)
* [Fields & Proxies](modeling/fields.md)
* [Derived Fields](modeling/derived_fields.md)
* [Mixins](modeling/mixins.md)
* [Validation & Hooks](modeling/validation.md)
* [Model Serialization](modeling/serialization.md)
* [Custom Types](modeling/custom_types.md)
* [Best Practices](modeling/best_practices.md)
* [Read-Only Models](modeling/readonly_models.md)
* [Keyless Models](modeling/keyless_models.md)
* [Bulk Operations (Model Layer)](modeling/bulk_operations.md)
* [Batch Processing (Backend Layer)](modeling/batch_processing.md)
* [Concurrency](modeling/concurrency.md)
* [Configuration Management](modeling/configuration_management.md)
* [DDL](modeling/ddl.md)
* [ModelDDLDeclaration Declarations](modeling/ddl_source.md)
* [ModelDDLDeclaration Examples](modeling/ddl_source_examples.md)
* [DDL Views](modeling/ddl_views.md)

## Relationships

* [Overview](relationships/README.md)
* [Definitions](relationships/definitions.md)
* [Many-to-Many](relationships/many_to_many.md)
* [Loading Strategies](relationships/loading.md)
* [Eager Loading Deep Dive](relationships/eager_loading.md)

## Querying Interface

* [Overview](querying/README.md)
* [ActiveQuery](querying/active_query.md)
* [CTEQuery](querying/cte_query.md)
* [SetOperationQuery](querying/set_operation_query.md)
* [Query Cheatsheet](querying/cheatsheet.md)
* [Query Recipes](querying/recipes.md)

## Connection Management

* [Overview](connection/README.md)
* [Connection Groups & Manager](connection/connection_management.md)
* [Connection Pool](connection/connection_pool.md)

## Worker Pool Module

* [Overview](worker_pool/README.md)
* [Worker Pool Guide](worker_pool/worker_pool.md)
* [Task Guide](worker_pool/task_guide.md)
* [Lifecycle Hooks](worker_pool/lifecycle_hooks.md)
* [Management & Statistics](worker_pool/management_statistics.md)
* [API Reference](worker_pool/api_reference.md)
* [Best Practices](worker_pool/best_practices.md)

## Performance

* [Overview](performance/README.md)
* [Strict vs Raw Modes](performance/modes.md)
* [Concurrency Control](performance/concurrency.md)
* [Caching](performance/caching.md)
* [Relation Cache Backends](performance/relation_cache.md)
* [Batch Operations](performance/batch_operations.md)

## Logging

* [Overview](logging/README.md)
* [Logger Namespace](logging/namespace.md)
* [Data Summarization](logging/data_summarization.md)
* [Per-Logger Configuration](logging/per_logger_config.md)

## Events

* [Overview](events/README.md)
* [Lifecycle Events](events/lifecycle.md)

## Backend System

* [Overview](backend/README.md)
* [Architecture](backend/architecture.md)
* [The Generic and Specific Layers](backend/capability-surface.md)
* [Backend Suggestions](backend/suggestions.md)
* [DML Write-Back](backend/dml_returning.md)
* [Table Reshape Across Backends](backend/table-reshape.md)
* [Partition recipes](examples/partition-recipes.md)
* [Query Explain](backend/explain.md)
* [Custom Backend](backend/custom_backend.md)

### Introspection

* [Overview](backend/introspection.md)
* [Capabilities](backend/introspection/capabilities.md)
* [Operational Families](backend/introspection/operations.md)
* [Column Data Profiles](backend/introspection/data-profiles.md)

### Named Backend

* [Named Expressions](backend/named_expression.md)
* [Named Connection](backend/named_connection.md)

### Expression System

* [Overview](backend/expression/README.md)
* [Core](backend/expression/core.md)
* [Clauses](backend/expression/clauses.md)
* [Predicates](backend/expression/predicates.md)
* [Functions](backend/expression/functions.md)
* [Statements](backend/expression/statements.md)
* [Data Types](backend/expression/types.md)
* [Advanced](backend/expression/advanced.md)
* [Limitations](backend/expression/limitations.md)
* [Serialization](backend/expression/serialization.md)
* [Extending Guide](backend/expression/extending.md)
* [Format Reference](backend/expression/format-reference.md)

### SQLite Backend

* [Overview](backend/sqlite/README.md)
    * [Introduction](backend/sqlite/introduction/README.md)
    * [Installation and Configuration](backend/sqlite/installation_and_configuration/README.md)
    * [SQLite Specific Features](backend/sqlite/backend_specific_features/README.md)
        * [Pragma](backend/sqlite/backend_specific_features/pragma.md)
        * [FTS5](backend/sqlite/backend_specific_features/fts5.md)
        * [Extension](backend/sqlite/backend_specific_features/extension.md)
    * [Transaction Support](backend/sqlite/transaction_support/README.md)
    * [Type Adapters](backend/sqlite/type_adapters/README.md)
    * [Testing](backend/sqlite/testing/README.md)
    * [Troubleshooting](backend/sqlite/troubleshooting/README.md)
    * [Scenarios](backend/sqlite/scenarios/README.md)
    * [Customization](backend/sqlite/customization/README.md)
    * [Custom SQLite Build](backend/sqlite/custom-sqlite-build.md)
    * [Command-Line Interface](backend/sqlite/cli/README.md)

## Migrations

* [Migration System (Backend Runtime)](migration/README.md)

## Command-Line Interface

* [Model Command-Line Interface](cli/README.md)
    * [DML](cli/dml.md)
    * [Bulk DML](cli/bulk.md)
    * [DQL](cli/dql.md)
    * [Set operations and CTEs](cli/set-cte.md)
    * [Connections](cli/connections.md)
    * [Output and pipes](cli/output.md)
    * [Errors](cli/errors.md)

## Testing

* [Overview](testing/README.md)
* [Strategies](testing/strategies.md)
* [Dummy Backend](testing/dummy.md)
* [Fixtures](testing/fixtures.md)
* [Backend Testing Guide](testing/backend_testing.md)
* [Testsuite Provider Guide](testing/provider_guide.md)

## Scenarios

* [Overview](scenarios/README.md)
* [FastAPI Integration](scenarios/fastapi.md)
* [GraphQL Integration](scenarios/graphql.md)
* [Parallel Worker Patterns](scenarios/parallel_workers.md)
