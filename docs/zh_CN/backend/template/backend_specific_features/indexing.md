# 索引

## 索引为何重要

数据库索引是一种数据结构，它以额外的存储空间和更慢的写入为代价加速数据检索。没有索引时，每个过滤或排序数据的查询都必须扫描整张表——全表扫描。对于百万行的表，这意味着即使只需要一行也要读取一百万行。

索引并非免费。每次插入、更新或删除行时，所有索引都必须更新。一个有十个索引的表，每次行变更就要写十条索引记录。索引设计的艺术，就是在读取速度与写入开销之间找到平衡。

## rhosocial-activerecord 如何处理索引

rhosocial-activerecord 允许你通过 `indexes()` 类方法在模型上声明索引。执行 DDL 操作时，框架会为你的后端生成相应的 `CREATE INDEX` 语句。

```python
class User(ActiveRecord):
    username: str
    email: str
    created_at: str

    @classmethod
    def table_name(cls) -> str:
        return 'users'

    @classmethod
    def indexes(cls) -> list:
        return [
            {'columns': ['email'], 'unique': True},
            {'columns': ['created_at']},
        ]
```

主键索引是自动的——无需声明。在模型上定义 `id: int | None = None` 时，会自动创建主键索引。

## 复合索引与最左前缀规则

复合索引覆盖多个列。列的顺序很重要：数据库可以利用该索引处理按索引列**前缀**过滤的查询，但对跳过前导列的查询无效。

考虑这个复合索引：

```python
{'columns': ['user_id', 'status', 'created_at']}
```

该索引能加速以下查询：

- `WHERE user_id = 1` —— 使用第一列
- `WHERE user_id = 1 AND status = 'active'` —— 使用前两列
- `WHERE user_id = 1 AND status = 'active' AND created_at > '2024-01-01'` —— 使用全部三列

但它**不能**帮助：

- `WHERE status = 'active'` —— 跳过了前导列
- `WHERE created_at > '2024-01-01'` —— 跳过了前两列

这就是最左前缀规则。设计复合索引时，把 `WHERE` 子句中最常用的列放在最前，其次是次常用的列，依此类推。

## 何时创建索引

一般规则是：**为任何出现在 `WHERE` 子句、`JOIN` 条件或 `ORDER BY` 子句中的列创建索引**。但并非每一列都值得建索引。

**合适的候选**：
- 选择性高的列（不同值很多，如 `email` 或 `uuid`）
- 经常用于 `WHERE` 子句的列
- 用于 `JOIN` 条件的列
- 用于 `ORDER BY` 且经常需要排序的列

**不合适的候选**：
- 选择性低的列（不同值很少，如 `boolean`，或只有 3-4 个值的 `status`）
- 小表（全表扫描比索引查找更快）
- 很少被查询的列

## 唯一索引

唯一索引强制任意两行在被索引列上不能有相同的值。它比普通索引更强——同时提供性能和数据完整性。

```python
class User(ActiveRecord):
    email: str

    @classmethod
    def indexes(cls) -> list:
        return [
            {'columns': ['email'], 'unique': True},
        ]
```

这既能防止重复的 email，又能加速 `User.query().where(User.c.email == 'alice@example.com')`。

## {database} 特有的索引类型

### MySQL 索引类型

MySQL InnoDB 默认使用 B-tree 索引。可用的索引类型取决于存储引擎：

**B-tree 索引**是默认类型，适用于大多数场景。它们支持等值与范围查询，也能用于 `ORDER BY` 优化。

**Hash 索引**仅在 MEMORY 表中可用，适用场景有限——支持等值查询，但不支持范围查询或 `ORDER BY`。

为 MySQL 选择索引策略时，要考虑存储引擎。InnoDB 支持行级锁和事务；MyISAM 支持表级锁，但在旧版本中对读密集负载更快。对大多数现代应用而言，InnoDB 是正确选择。

```python
class User(ActiveRecord):
    @classmethod
    def engine(cls) -> str:
        return 'InnoDB'
```

### PostgreSQL 索引类型

PostgreSQL 在标准 B-tree 之外提供多种索引类型，各自针对不同的数据模式：

**B-tree**（默认）适用于大多数查询——等值判断、范围查询和 `ORDER BY`。未指定索引类型时，PostgreSQL 使用 B-tree。

**GIN**（Generalized Inverted Index，通用倒排索引）面向复合值：数组、JSONB 和全文检索向量。当你需要在列内容*内部*搜索，而不是匹配列本身时，使用 GIN。

```python
class Article(ActiveRecord):
    tags: list  # PostgreSQL array type

    @classmethod
    def indexes(cls) -> list:
        return [
            {'columns': ['tags'], 'type': 'GIN'},
        ]
```

**GiST**（Generalized Search Tree，通用搜索树）处理几何数据、范围类型和全文检索。用 GiST 处理 PostGIS 的空间查询或范围包含查询。

**BRIN**（Block Range Index，块范围索引）为表的每个块存储最小值和最大值。它非常小，适合数据自然有序（如日志表的时间戳）的大表。BRIN 对随机数据没有用处。

**部分索引**只索引满足条件的行。当你经常查询某个子集时非常有用：

```python
class Order(ActiveRecord):
    status: str

    @classmethod
    def indexes(cls) -> list:
        return [
            {
                'columns': ['status'],
                'where': "status = 'pending'",
            },
        ]
```

该索引只覆盖待处理的订单，比 `status` 上的完整索引小得多，维护也更快。

### 各后端支持哪些索引功能？

| 功能 | SQLite | MySQL | PostgreSQL |
|---------|--------|-------|------------|
| B-tree 索引 | 是 | 是 | 是 |
| Hash 索引 | 否 | 是（仅 MEMORY） | 是 |
| GIN 索引 | 否 | 否 | 是 |
| GiST 索引 | 否 | 否 | 是 |
| BRIN 索引 | 否 | 否 | 是 |
| 部分索引 | 是 | 否 | 是 |
| 函数索引 | 是 | 否 | 是 |
| 并发创建索引 | 否 | 否 | 是（CREATE INDEX CONCURRENTLY） |
| 全文索引 | 是（FTS5） | 是（FULLTEXT） | 是（GIN + tsvector） |

## 用 EXPLAIN 验证索引使用

验证索引是否被使用的最佳方法是对查询运行 EXPLAIN。EXPLAIN 显示执行计划——数据库是在做全表扫描还是使用索引。

```python
result = User.query().where(User.c.email == 'alice@example.com').explain()
for line in result:
    print(line)
```

如果你看到全表扫描（MySQL 中 type 为 `ALL`，PostgreSQL 中为 `Seq Scan`），说明索引未被使用。常见原因包括：

- 该列没有索引
- 索引存在但与查询模式不匹配（违反最左前缀）
- 表太小，优化器更倾向于全表扫描
- 查询对被索引列使用了函数，阻止了索引使用

详细用法与输出解读见 [EXPLAIN](explain.md)。

## 写入开销的权衡

每个索引都会拖慢写入。插入一行时，数据库必须更新该表上的所有索引。更新被索引的列时，数据库必须删除旧索引项并插入新项。

对于写密集的负载，索引要保守。二十个索引的表插入速度会明显慢于三个索引的表。添加索引前先分析真实的查询模式——不要"以防万一"地给每一列都建索引。

## 另请参阅

- [EXPLAIN](explain.md) —— 查询计划分析
- [方言表达式](dialect.md) —— 功能检测与协议系统
- [核心：性能](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/performance)

💡 *AI Prompt:* "什么时候该用复合索引，而不是多个单列索引？"
