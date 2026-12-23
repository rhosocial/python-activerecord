# 目录

* [rhosocial-activerecord 文档](README.md)

## 简介

* [概述](introduction/README.md)
* [AI 辅助开发](introduction/ai_assistance.md)
* [术语表](introduction/glossary.md)
* [来自其他框架](introduction/coming_from_frameworks.md)
* [设计哲学](introduction/philosophy.md)
* [核心特性](introduction/key_features.md)
* [技术选型指南](introduction/comparison.md)
* [架构设计](introduction/architecture.md)

### 竞品分析

* [概述](introduction/competitor_analysis/README.md)
* [Django ORM](introduction/competitor_analysis/django_orm.md)
* [SQLAlchemy](introduction/competitor_analysis/sqlalchemy.md)
* [SQLModel](introduction/competitor_analysis/sqlmodel.md)
* [Peewee](introduction/competitor_analysis/peewee.md)
* [Tortoise ORM](introduction/competitor_analysis/tortoise_orm.md)
* [与 Prisma Client Python 对比](introduction/competitor_analysis/prisma.md)
* [总结](introduction/competitor_analysis/summary.md)
* [其他 ORM 不具备的独有能力](introduction/competitor_analysis/distinguishing_features.md)

## 快速入门

* [概述](getting_started/README.md)
* [安装指南](getting_started/installation.md)
* [数据库配置](getting_started/configuration.md)
* [快速开始](getting_started/quick_start.md)
* [第一个 CRUD 应用](getting_started/first_crud.md)
* [常见错误解决](getting_started/troubleshooting.md)

## 模型定义

* [概述](modeling/README.md)
* [定义总览](modeling/definition.md)
* [字段定义](modeling/fields.md)
* [推导字段](modeling/derived_fields.md)
* [Mixin 与复用](modeling/mixins.md)
* [验证与生命周期](modeling/validation.md)
* [模型序列化](modeling/serialization.md)
* [自定义类型](modeling/custom_types.md)
* [模型最佳实践](modeling/best_practices.md)
* [只读模型](modeling/readonly_models.md)
* [无主键模型](modeling/keyless_models.md)
* [批量处理（模型层）](modeling/bulk_operations.md)
* [批量处理（后端层）](modeling/batch_processing.md)
* [并发](modeling/concurrency.md)
* [配置管理](modeling/configuration_management.md)
* [DDL](modeling/ddl.md)
* [ModelDDLDeclaration 声明收集](modeling/ddl_source.md)
* [ModelDDLDeclaration 使用示例](modeling/ddl_source_examples.md)
* [DDL 视图](modeling/ddl_views.md)

## 关联关系

* [概述](relationships/README.md)
* [基础关系](relationships/definitions.md)
* [多对多关系](relationships/many_to_many.md)
* [加载策略](relationships/loading.md)
* [预加载详解](relationships/eager_loading.md)

## 查询接口

* [概述](querying/README.md)
* [ActiveQuery](querying/active_query.md)
* [CTEQuery](querying/cte_query.md)
* [SetOperationQuery](querying/set_operation_query.md)
* [查询速查表](querying/cheatsheet.md)
* [复杂查询实战](querying/recipes.md)

## 连接管理

* [概述](connection/README.md)
* [连接组与连接管理器](connection/connection_management.md)
* [连接池](connection/connection_pool.md)

## Worker Pool 模块

* [概述](worker_pool/README.md)
* [Worker Pool 使用指南](worker_pool/worker_pool.md)
* [任务指南](worker_pool/task_guide.md)
* [生命周期钩子](worker_pool/lifecycle_hooks.md)
* [管理与统计](worker_pool/management_statistics.md)
* [API 参考](worker_pool/api_reference.md)
* [最佳实践](worker_pool/best_practices.md)

## 性能与优化

* [概述](performance/README.md)
* [运行模式](performance/modes.md)
* [并发控制](performance/concurrency.md)
* [缓存机制](performance/caching.md)
* [关系缓存后端](performance/relation_cache.md)
* [批量操作](performance/batch_operations.md)

## 日志系统

* [概述](logging/README.md)
* [日志命名空间](logging/namespace.md)
* [数据摘要](logging/data_summarization.md)
* [按层级配置](logging/per_logger_config.md)

## 事件系统

* [概述](events/README.md)
* [生命周期事件](events/lifecycle.md)

## 后端系统

* [概述](backend/README.md)
* [架构设计](backend/architecture.md)
* [通用层与具体层](backend/capability-surface.md)
* [后端建议](backend/suggestions.md)
* [DML 写回](backend/dml_returning.md)
* [跨后端的表重塑](backend/table-reshape.md)
* [????](examples/partition-recipes.md)
* [查询解释接口](backend/explain.md)
* [自定义后端](backend/custom_backend.md)

### 内省

* [概述](backend/introspection.md)
* [能力探针](backend/introspection/capabilities.md)
* [运维家族](backend/introspection/operations.md)
* [列数据剖面](backend/introspection/data-profiles.md)

### 命名后端 (Named Backend)

* [命名表达式](backend/named_expression.md)
* [命名连接](backend/named_connection.md)

### 表达式系统

* [概述](backend/expression/README.md)
* [核心](backend/expression/core.md)
* [子句](backend/expression/clauses.md)
* [谓词](backend/expression/predicates.md)
* [函数](backend/expression/functions.md)
* [语句](backend/expression/statements.md)
* [数据类型](backend/expression/types.md)
* [高级用法](backend/expression/advanced.md)
* [限制](backend/expression/limitations.md)
* [序列化](backend/expression/serialization.md)
* [扩展指南](backend/expression/extending.md)
* [格式参考](backend/expression/format-reference.md)

### SQLite 后端

* [概述](backend/sqlite/README.md)
    * [简介](backend/sqlite/introduction/README.md)
    * [安装与配置](backend/sqlite/installation_and_configuration/README.md)
    * [SQLite 特有功能](backend/sqlite/backend_specific_features/README.md)
        * [Pragma](backend/sqlite/backend_specific_features/pragma.md)
        * [FTS5](backend/sqlite/backend_specific_features/fts5.md)
        * [扩展](backend/sqlite/backend_specific_features/extension.md)
    * [事务支持](backend/sqlite/transaction_support/README.md)
    * [类型适配器](backend/sqlite/type_adapters/README.md)
    * [测试](backend/sqlite/testing/README.md)
    * [故障排除](backend/sqlite/troubleshooting/README.md)
    * [应用场景](backend/sqlite/scenarios/README.md)
    * [自定义](backend/sqlite/customization/README.md)
    * [自定义 SQLite 编译用于测试](backend/sqlite/custom-sqlite-build.md)
    * [命令行界面](backend/sqlite/cli/README.md)

## 迁移

* [后端迁移系统（运行时）](migration/README.md)

## 命令行工具

* [模型命令行接口](cli/README.md)
    * [DML](cli/dml.md)
    * [批量 DML](cli/bulk.md)
    * [DQL](cli/dql.md)
    * [集合操作与 CTE](cli/set-cte.md)
    * [连接与模型引用](cli/connections.md)
    * [输出与管道](cli/output.md)
    * [错误](cli/errors.md)

## 测试指南

* [概述](testing/README.md)
* [测试策略](testing/strategies.md)
* [Dummy Backend](testing/dummy.md)
* [测试夹具](testing/fixtures.md)
* [后端测试指南](testing/backend_testing.md)
* [Testsuite Provider 指南](testing/provider_guide.md)

## 场景实战

* [概述](scenarios/README.md)
* [FastAPI 集成](scenarios/fastapi.md)
* [GraphQL 集成](scenarios/graphql.md)
* [并行 Worker 模式](scenarios/parallel_workers.md)
