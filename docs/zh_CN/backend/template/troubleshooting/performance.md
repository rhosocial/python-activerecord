# 性能问题

## 概述

本文档介绍 {backend} 后端的常见性能问题及其解决方案。

## 慢查询分析

### 启用慢查询日志

<!-- 记录后端特有的慢查询日志。示例：

#### MySQL

```sql
SET GLOBAL slow_query_log = 1;
SET GLOBAL long_query_time = 1;
SET GLOBAL slow_query_log_file = '/var/log/mysql/slow.log';
```

#### PostgreSQL

```sql
ALTER SYSTEM SET log_min_duration_statement = 1000;  -- 1 second
SELECT pg_reload_conf();
```

-->

### 使用 EXPLAIN

用 EXPLAIN 分析慢查询：

```python
# Get the execution plan
result = User.query().where(User.c.age >= 18).explain()

for line in result:
    print(line)
```

详细用法见 [EXPLAIN](../backend_specific_features/explain.md)。

## 常见性能问题

### 缺少索引

**症状**：大表上的全表扫描。

**解决方案**：添加合适的索引：

```python
class User(ActiveRecord):
    @classmethod
    def indexes(cls) -> list:
        return [
            {'columns': ['email'], 'unique': True},
            {'columns': ['created_at']},
        ]
```

### SELECT * 的开销

**症状**：取回了不需要的数据。

**解决方案**：只选择需要的列：

```python
# ❌ Bad: fetches all columns
users = User.query().all()

# Good: select specific columns
users = User.query().select(User.c.id, User.c.username).all()
```

### N+1 查询问题

**症状**：大量小查询代替了一次连接查询。

**解决方案**：使用预加载：

```python
# ❌ Bad: N+1 queries
users = User.query().all()
for user in users:
    posts = user.posts()  # separate query for each user

# Good: eager loading with with_()
users = User.query().with_('posts').all()
```

## 连接超时

如果查询超时：

```python
config = {Backend}ConnectionConfig(
    host='localhost',
    port={port},
    database='myapp',
    username='app',
    password='secret',
    connect_timeout=30,
    read_timeout=60,
    write_timeout=60,
)
```

## 另请参阅

- [EXPLAIN](../backend_specific_features/explain.md) —— 查询计划分析
- [索引](../backend_specific_features/indexing.md) —— 索引优化
- [核心：性能](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/performance)

💡 *AI Prompt:* "如何优化一个缓慢的 {database} 查询？"
