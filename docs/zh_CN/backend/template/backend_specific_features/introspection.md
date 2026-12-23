# 内省

## 两层架构

内省 API 遵循与表达式相同的两层模式：

1. **核心层** —— `Introspector` 接口提供在所有后端上行为一致的通用方法（`list_tables()`、`list_columns()`、`list_indexes()`、`list_foreign_keys()`）。

2. **后端层** —— 每个后端用数据库特有的系统表实现内省器。MySQL 查询 `information_schema` 并使用 `SHOW` 命令；PostgreSQL 查询 `pg_catalog`；SQLite 读取 `sqlite_master`。

## 问题的三个层次

每个内省家族都属于三个层次之一，核心 API 对它们的处理方式不同：

1. **声明** —— 目录说某个对象是什么：数据库、表、列、索引、键、视图、触发器。廉价、可缓存，通常只需一次目录查询。
2. **运行** —— 引擎在运行时统计到的内容：使用计数、未使用索引、运行时指标、依赖关系、DDL。数字只在引擎的统计窗口内有效，因此它的 `source` 会随之一同给出。
3. **数据** —— 行实际持有的内容，而非声明承诺的内容：数据剖面、频繁值、连接覆盖率。`None` 表示未测量，每个回答都会注明其来源。

后端要在三个地方都实现一个家族，而不是只在一个地方：语句类声明问题，方言格式化器渲染它，内省器解析行，CLI 为其定义类型，测试加以证明。

## 作者的义务

能力探针是承诺，不是愿望清单。从外部看，项目的 §6 规则意思是：

- **如果你的探针回答 `True`**，该家族就必须有语句类、方言格式化器、解析器、CLI 类型和测试。缺少任何一项的 `True` 都是说谎的 `False`。
- **如果你的引擎无法回答**，探针就回答 `False`，并把原因写进探针的 docstring：引擎缺少什么，调用方应该改做什么。没有说明原因的 `False` 与无人实现的 `False` 无法区分。

探针也是调用方了解情况的唯一正确方式；不要从空结果推断支持。

## 基本用法

### 获取内省器

```python
# Get the introspector from the backend
introspector = User.backend().introspector

# List all tables
tables = introspector.list_tables()
print(tables)  # ['users', 'posts', 'comments']
```

### 数据库信息

```python
info = introspector.get_database_info()
print(info)
```

### 列出表

```python
# List all tables
tables = introspector.list_tables()

# List tables with pattern matching
tables = introspector.list_tables(pattern='user%')
```

### 查询列

```python
columns = introspector.list_columns('users')
for col in columns:
    print(f"{col.name}: {col.type}")
```

### 查询索引

```python
indexes = introspector.list_indexes('users')
for idx in indexes:
    print(f"{idx.name}: {idx.columns}")
```

### 查询外键

```python
fks = introspector.list_foreign_keys('posts')
for fk in fks:
    print(f"{fk.column} -> {fk.referenced_table}.{fk.referenced_column}")
```

### 查询视图

```python
views = introspector.list_views()
```

## {database} 特有的行为

### MySQL：ShowIntrospector

MySQL 通过 SHOW 命令提供额外的内省：

```python
from rhosocial.activerecord.backend.impl.{backend}.introspection import ShowIntrospector

show = ShowIntrospector(backend)

# SHOW CREATE TABLE
ddl = show.create_table('users')

# SHOW COLUMNS
columns = show.columns('users')

# SHOW TABLE STATUS
status = show.table_status('users')

# SHOW DATABASES
databases = show.databases()

# SHOW VARIABLES
variables = show.variables()
```

### PostgreSQL：Schema 支持

PostgreSQL 支持多个 schema：

```python
# List schemas
schemas = introspector.list_schemas()

# Introspect a specific schema
columns = introspector.list_columns('users', schema='public')
```

### PostgreSQL：物化视图

PostgreSQL 区分视图与物化视图：

```python
views = introspector.list_views(include_materialized=True)
```

### 后端特有的索引类型

| 后端 | 支持的索引类型 |
|---------|----------------------|
| MySQL | B-Tree、Hash（InnoDB） |
| PostgreSQL | B-Tree、GIN、GiST、SPGIST、BRIN |
| SQLite | B-Tree |

## 运行时能发现什么？

你可以用协议系统检查内省能力。该表面分为四个家族——结构、运行统计、数据剖面和 DDL 提取——因此后端可以回答一个问题而不声称支持其他问题：

| 家族协议 | 问题 |
|-----------------|----------|
| `StructureIntrospectionSupport` | 目录说某个对象是什么 |
| `OperationalStatsIntrospectionSupport` | 引擎在运行时统计到了什么 |
| `DataProfileIntrospectionSupport` | 行实际持有的是什么 |
| `DdlExtractionIntrospectionSupport` | 重建对象所需的文本 |

请检查下面代码块所用方法所属的家族；对该家族探针回答 `False` 的方言会被如实报告，而不是被跳过。

```python
from rhosocial.activerecord.backend.dialect.protocols import (
    StructureIntrospectionSupport,
    PartitionSupport,
)

dialect = backend.dialect

# Check if the catalogue is readable at all
if isinstance(dialect, StructureIntrospectionSupport):
    # Check specific introspection features
    if dialect.supports_table_introspection():
        tables = introspector.list_tables()

    if dialect.supports_column_introspection():
        columns = introspector.list_columns('users')

    if dialect.supports_index_introspection():
        indexes = introspector.list_indexes('users')

    if dialect.supports_foreign_key_introspection():
        fks = introspector.list_foreign_keys('posts')

    if dialect.supports_view_introspection():
        views = introspector.list_views()

# Partition metadata is its own question on PartitionSupport, not an
# introspection-family probe (PostgreSQL, MySQL).
if isinstance(dialect, PartitionSupport) and dialect.supports_partition_metadata_introspection():
    partitions = introspector.get_partition_state('users')
```

### 是示意，不是矩阵

下表展示能力回答的*形态*，每层一行。这些回答只是示例，并非关于任何引擎的事实；不要把它们抄进其他后端的文档。

| 层次 | 探针 | 示例回答 |
|-------|-------|-------------------|
| 声明 | `supports_table_introspection()` | `True` |
| 运行 | `supports_unused_indexes_detection()` | `False` —— 引擎不保留逐索引计数器 |
| 数据 | `supports_column_data_profile()` | `True` |

真实后端支持什么，权威来源是该后端自己的文档以及探针本身：探针返回的 `True` 就是[作者的义务](#作者的义务)中描述的承诺，而后端文档会说明其回答的含义以及覆盖的统计窗口。

## 异步 API

```python
# Async introspection
tables = await async_introspector.list_tables()
columns = await async_introspector.list_columns('users')
```

## 缓存管理

内省器会缓存结果以避免重复查询：

```python
# Clear all cache
introspector.clear_cache()

# Clear cache for a specific table
introspector.clear_cache(table='users')
```

## 命令行内省

```bash
# List tables
python -m rhosocial.activerecord.backend.impl.{backend}.cli introspect tables

# Describe a table
python -m rhosocial.activerecord.backend.impl.{backend}.cli introspect columns users

# Output formats
python -m rhosocial.activerecord.backend.impl.{backend}.cli introspect tables -o json
python -m rhosocial.activerecord.backend.impl.{backend}.cli introspect tables -o csv
```

## 另请参阅

- [方言表达式](dialect.md) —— 功能检测与协议系统
- [核心：内省](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/introspection)

💡 *AI Prompt:* "如何查看 {database} 表上存在哪些索引？"
