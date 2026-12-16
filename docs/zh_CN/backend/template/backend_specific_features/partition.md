# {database} 分区

## 概述

表分区把大表拆分成更小、更易管理的片段。各后端的分区支持差异很大——有些后端具备完善的分区能力，另一些则完全不支持。

### 哪些后端支持分区？

| 后端 | 分区 | 策略 |
|---------|-------------|------------|
| PostgreSQL | 是（PG 10+） | RANGE、LIST、HASH |
| MySQL | 是（5.1+） | RANGE、LIST、HASH、KEY、COLUMNS、子分区 |
| SQLite | **否** | — |
| MariaDB | 是 | RANGE、LIST、HASH、KEY、COLUMNS |
| SQL Server | 是 | RANGE、LIST、HASH（2016 起） |
| Oracle | 是 | RANGE、LIST、HASH、复合、interval |

如果你的目标数据库不支持分区，本节不适用。你可以在运行时检查：

```python
dialect = backend.dialect

if dialect.supports_table_partitioning():
    # Create partitioned tables
    ...
else:
    # This backend does not support partitioning — use regular tables
    ...
```

> **分区本质上是后端特有的。** 分区子句与定义语法因数据库而异，因此每个后端提供自己的表达式类与格式化器。

## 支持的策略

### PostgreSQL 分区

PostgreSQL 支持 RANGE、LIST 和 HASH 分区（声明式，自 PG 10+ 起）：

| 策略 | 说明 | 示例 |
|----------|-------------|---------|
| RANGE | 按值范围分区 | `PARTITION BY RANGE (created_at)` |
| LIST | 按离散值分区 | `PARTITION BY LIST (region)` |
| HASH | 按列的哈希分区 | `PARTITION BY HASH (user_id)` |

PostgreSQL 创建分区使用 `CREATE TABLE ... PARTITION OF parent FOR VALUES ...` 语法。

### MySQL 分区

MySQL 支持 RANGE、LIST、HASH 和 KEY 分区，以及子分区：

| 策略 | 说明 | 示例 |
|----------|-------------|---------|
| RANGE | 按值范围分区 | `PARTITION BY RANGE (year)` |
| RANGE COLUMNS | 按列值分区 | `PARTITION BY RANGE COLUMNS (date)` |
| LIST | 按离散值分区 | `PARTITION BY LIST (region_id)` |
| LIST COLUMNS | 按列值分区 | `PARTITION BY LIST COLUMNS (status)` |
| HASH | 按列的哈希分区 | `PARTITION BY HASH (id)` |
| KEY | 按 key 分区 | `PARTITION BY KEY (id)` |

MySQL 支持子分区（对分区再分区），PostgreSQL 不支持。

## 创建分区表

> **声明分区。** 分区通过构造后端特有的表达式类并传给
> `CreateTableStatement(partition=...)` 来声明。下面的示例展示表达式层面的路径。

### PostgreSQL 示例

```python
from rhosocial.activerecord.backend.impl.postgres.expression.ddl.partition import (
    PostgresCreatePartitionExpression,
)

# Create a partitioned table via backend-specific expression
# Backend-specific partition expression
```

### MySQL 示例

```python
from rhosocial.activerecord.backend.impl.mysql.expression.partition import (
    MySQLPartitionClause,
)

# Create a partitioned table via backend-specific expression
# Backend-specific partition expression
```

## 方言功能检测

```python
# Check if the backend supports partitioning at all
if not dialect.supports_table_partitioning():
    raise UnsupportedError("This backend does not support table partitioning")

# Check specific partition strategies
if dialect.supports_range_table_partitioning():
    # RANGE partitioning is available
    ...

if dialect.supports_list_table_partitioning():
    # LIST partitioning is available
    ...

if dialect.supports_hash_table_partitioning():
    # HASH partitioning is available
    ...
```

## 另请参阅

- [DDL 操作](../../../modeling/ddl.md) —— 模式管理
- [方言表达式](dialect.md) —— 功能检测与协议系统
- [核心：DDL](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/ddl)

💡 *AI Prompt:* "什么时候应该用分区，而不是简单地加索引？"
