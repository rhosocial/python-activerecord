# EXPLAIN

## 概述

EXPLAIN 展示 {database} 执行查询时使用的执行计划。每个后端都有自己的 EXPLAIN 语法——本文档介绍 {database} 特有的实现。

### 哪些后端支持 EXPLAIN？

所有后端都支持基本的 EXPLAIN。差异在于选项与输出格式：

| 功能 | SQLite | MySQL | PostgreSQL |
|---------|--------|-------|------------|
| 基本 EXPLAIN | 是 | 是 | 是 |
| EXPLAIN ANALYZE | 是 | 是（8.0.18+） | 是 |
| FORMAT=JSON | 否 | 是 | 是（FORMAT JSON） |
| FORMAT=TREE | 否 | 是（8.0.16+） | 否 |
| BUFFERS 选项 | 否 | 否 | 是 |
| 代价细节 | 否 | 否 | 是 |

## {database} EXPLAIN 语法

### MySQL 语法

MySQL 使用 `EXPLAIN`，选项放在语句之前：

```sql
EXPLAIN [ANALYZE] [FORMAT=TEXT|JSON|TREE|TRADITIONAL] SELECT ...
```

- `FORMAT=TEXT` —— 默认，人类可读
- `FORMAT=JSON` —— 结构化输出
- `FORMAT=TREE` —— 层级化（MySQL 8.0.16+）
- `ANALYZE` —— 真正执行查询（MySQL 8.0.18+）

### PostgreSQL 语法

PostgreSQL 使用 `EXPLAIN`，选项放在括号中：

```sql
EXPLAIN [(ANALYZE, BUFFERS, FORMAT JSON)] SELECT ...
```

- `(ANALYZE)` —— 真正执行查询
- `(BUFFERS)` —— 显示缓冲区使用情况
- `(FORMAT JSON|YAML|XML|TEXT)` —— 输出格式

### SQLite 语法

SQLite 使用更简单的语法：

```sql
EXPLAIN [QUERY PLAN] SELECT ...
```

SQLite 不以 MySQL/PostgreSQL 的方式支持 `FORMAT=JSON` 或 `ANALYZE`。`QUERY PLAN` 选项显示高层级计划。

## 通过查询构造器访问

```python
# Get EXPLAIN result for a query
result = User.query().where(User.c.age >= 18).explain()

# Iterate over plan lines
for line in result:
    print(line)
```

## 输出格式

### MySQL 结果结构

| 字段 | 说明 |
|-------|-------------|
| id | 查询步骤标识 |
| select_type | SELECT 的类型 |
| table | 正在访问的表 |
| type | 访问类型（ALL、index、range、ref、eq_ref、const） |
| possible_keys | 可能的索引 |
| key | 实际使用的索引 |
| rows | 估算检查的行数 |
| Extra | 附加信息 |

### PostgreSQL 结果结构

PostgreSQL 返回计划行，每行只有一个 `line` 字段，包含格式化后的文本。

### SQLite 结果结构

SQLite 返回简化的计划，包含 `id`、`parent` 和 `detail` 列。

## EXPLAIN ANALYZE

```python
# Actually execute the query and show real execution stats
result = User.query().where(User.c.age >= 18).explain(analyze=True)
```

**MySQL**：`ANALYZE` 会真正执行查询，显示实际行数与耗时。自 MySQL 8.0.18 起可用。

**PostgreSQL**：`ANALYZE` 会真正执行查询。加上 `BUFFERS` 可获得更多细节：`EXPLAIN (ANALYZE, BUFFERS)`。

**SQLite**：`EXPLAIN QUERY PLAN` 只显示计划而不执行。SQLite 没有真正执行并显示耗时的 `ANALYZE`。

## 阅读输出

### 需要关注什么

| 警示信号 | MySQL | PostgreSQL | 含义 |
|--------------|-------|------------|---------|
| 全表扫描 | `type: ALL` | `Seq Scan` | 未使用索引——检查 WHERE 中的列 |
| 索引不对 | `key: NULL` | `Index Scan using other_index` | 优化器的选择与预期不同 |
| 行数估算过高 | `rows: 1000000` | `rows=1000000` | 查询可能很慢——考虑添加索引 |

### MySQL 访问类型（type 列）

从最好到最差：

| 类型 | 含义 |
|------|---------|
| `const` | 最多一行——主键或唯一索引查找 |
| `eq_ref` | 每次连接一行——主键或唯一索引 |
| `ref` | 索引查找，可能返回多行 |
| `range` | 索引范围扫描 |
| `index` | 全索引扫描（优于 ALL） |
| `ALL` | 全表扫描——考虑添加索引 |

### PostgreSQL 扫描类型

| 类型 | 含义 |
|------|---------|
| `Index Scan` | 高效使用索引 |
| `Index Only Scan` | 所有数据都来自索引（最佳情况） |
| `Bitmap Index Scan` | 合并多个索引查找 |
| `Seq Scan` | 全表扫描——考虑添加索引 |

## 版本兼容性

| 功能 | 最低 {database} 版本 |
|---------|---------------------------|
| EXPLAIN | 所有版本 |
| EXPLAIN ANALYZE | MySQL 8.0.18+ / PostgreSQL 9.1+ |
| FORMAT=JSON | MySQL 5.7+ / PostgreSQL 8.0+ |

## 最佳实践

1. **优化前先看 EXPLAIN** —— 添加索引前务必确认执行计划
2. **检查全表扫描** —— 留意 `type: ALL`（MySQL）或 `Seq Scan`（PostgreSQL）
3. **验证索引使用** —— 确认预期的索引出现在输出中
4. **前后对比** —— 添加索引前后各运行一次 EXPLAIN

## 另请参阅

- [索引](indexing.md) —— 索引创建与优化
- [方言表达式](dialect.md) —— 功能检测与协议系统
- [核心：查询解释](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/explain)

💡 *AI Prompt:* "如何阅读 EXPLAIN 输出以找出慢查询？"
