# 方言表达式

## 表达式设计原则

理解这些原则对于使用表达式系统至关重要：

### 1. 表达式是声明式的

表达式实例**收集所有影响 SQL 生成的参数**。它是数据容器，不是 SQL 生成器。当你构造 `ComparisonPredicate(dialect, ComparisonOperator.GTE, Column(dialect, "age"), Parameter(dialect, 18))` 时，你是在构建一个捕获列名、运算符和值的数据结构——而不是在生成 SQL。

### 2. 委托给方言

调用 `to_sql()` 时，表达式委托给所绑定方言的 `format_*()` 方法。表达式从不直接拼接 SQL 字符串。方言根据以下因素决定实际的 SQL 语法：
- 后端类型（MySQL、PostgreSQL、SQLite 等）
- 方言版本（如 MySQL 5.7 与 8.0）
- 功能开关（如 `supports_returning_insert()`）
- 表达式的参数

### 3. DataType 也是表达式

DataType 类继承自 `BaseExpression`。它们遵循相同的委托模式：`to_sql()` 调用 `dialect.format_data_type(self)`。这意味着 `IntegerType`、`VarCharType`、`TimestampType` 等都是通过委托方言来渲染的表达式。

### 4. 序列化支持

由于表达式实例收集了所有影响 SQL 生成的参数，它们可以被**序列化**（如转为 JSON）并无损地**反序列化**回来。这使查询计划缓存、跨进程传输查询以及存储查询定义以供稍后执行成为可能。

### 5. 组合优于继承

表达式通过组合 mixin（`ComparisonMixin`、`ArithmeticMixin`、`LogicalMixin`）获得能力，而不是通过深层继承层级。这使类型层级保持扁平且可组合。

## 两层架构

rhosocial-activerecord 的表达式系统有两层：

1. **核心层** —— 表达式类（`Column`、`Parameter`、`FunctionCall`、`ComparisonPredicate` 等）存储数据并定义 SQL 表达式的结构。它们自己不格式化 SQL，而是每次 `to_sql()` 都委托给 `self.dialect.format_*()` 方法。

2. **方言层** —— 每个后端提供一个方言类，组合数十个 mixin 类。方言的 `format_*()` 方法生成 {database} 特有的 SQL 语法。后端特有的 mixin 覆盖核心 mixin 以定制格式化。

这意味着**同一个表达式类**会根据所配置的后端生成不同的 SQL：

```python
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonOperator,
    ComparisonPredicate,
    Parameter,
)

# Core expression — works on any backend
expr = ComparisonPredicate(
    dialect, ComparisonOperator.GTE, Column(dialect, "age"), Parameter(dialect, 18)
)

# On MySQL dialect:   `age` >= %s
# On PostgreSQL dialect: "age" >= $1
# On SQLite dialect:  "age" >= ?
```

## 发现功能支持

并非每个后端都支持每项功能。PostgreSQL 有 JSONB 数组和 LATERAL JOIN；MySQL 有 ROLLUP 但没有 CUBE；SQLite 没有表分区。rhosocial-activerecord 提供**基于协议的能力系统**，让你在运行时发现后端支持什么。

### 协议类

每个功能组都在 `rhosocial.activerecord.backend.dialect.protocols` 中定义为 `@runtime_checkable` 的 Protocol。这些协议描述方言为声明支持某个功能组必须实现的接口。

```python
from rhosocial.activerecord.backend.dialect.protocols import (
    CTESupport,
    JSONSupport,
    PartitionSupport,
    WindowFunctionSupport,
)
```

### 用 isinstance 检查

由于协议是 `@runtime_checkable` 的，你可以检查方言是否实现了某个功能组：

```python
from rhosocial.activerecord.backend.dialect.protocols import WindowFunctionSupport

# dialect is your configured backend's dialect (backend.dialect)

if isinstance(dialect, WindowFunctionSupport):
    # Window functions are available — check version-gated specifics
    if dialect.supports_window_frame_clause():
        # Frame clause (ROWS BETWEEN ...) is available
        ...
```

### 检查具体功能

每个协议暴露返回 `True` 或 `False` 的 `supports_*()` 方法。这些方法可能受版本限制——后端可能只在新版本上支持某项功能：

```python
# Check if the backend supports a specific feature
if dialect.supports_returning_insert():
    # RETURNING can be attached to an INSERT statement
    ...

if dialect.supports_json_type():
    # Use JSON column type
    ...

if dialect.supports_table_partitioning():
    # Create partitioned tables
    ...
```

### 强制要求支持

当某项功能是必需（而非可选）时，使用会抛出明确异常的守卫方法：

```python
from rhosocial.activerecord.backend.dialect.protocols import PartitionSupport
from rhosocial.activerecord.backend.dialect.exceptions import (
    ProtocolNotImplementedError,
    UnsupportedFeatureError,
)

# Enforce that the protocol is implemented at all
try:
    dialect.require_protocol(PartitionSupport, "table partitioning", "MyMigration")
except ProtocolNotImplementedError as e:
    print(f"This backend does not implement partitioning: {e}")

# Enforce that a specific feature variant is supported
try:
    dialect.check_feature_support("supports_list_table_partitioning", "LIST partitioning")
except UnsupportedFeatureError as e:
    print(f"This backend does not support LIST partitioning: {e}")
```

### 底层工作原理

系统有三层：

1. **协议声明** —— 方言类把 Protocol 类列为其基类。这使 `isinstance(dialect, SomeProtocol)` 返回 `True`。

2. **通用 mixin 默认值** —— 通用 mixin（如 `CTEMixin`、`JSONMixin`、`PartitionMixin`）提供默认实现：每个 `supports_*()` 方法返回 `False`，每个 `format_*()` 方法抛出 `UnsupportedFeatureError`。这是安全的默认值。

3. **后端特有的覆盖** —— 后端 mixin 覆盖 `supports_*()` 方法使其返回 `True`（通常带版本限制），并提供真正的 `format_*()` 实现。

这意味着你永远不必猜测——如果某项功能不受支持，你会在 SQL 生成时得到明确的错误，而不是晦涩的数据库错误。

## 常用表达式类

以下表达式类在所有后端间共享，位于 `rhosocial.activerecord.backend.expression`：

| 类 | 用途 |
|-------|---------|
| `Column` | 列引用 |
| `Parameter` | 参数占位符（如 `?`、`%s`、`$1`） |
| `FunctionCall` | 函数调用（`FUNC(args)`），聚合 `FILTER (WHERE ...)` 与窗口 `OVER (...)` |
| `Subquery` | 作为表达式的子查询 |
| `Table` | 命名关系的表对象 |
| `NamedRelationRef` | FROM 列表中的关系，可选别名 |
| `AllColumnsWildcard` | `*` 通配符 |
| `ComparisonPredicate` | `=`、`!=`、`>`、`>=`、`<`、`<=` |
| `LikePredicate` | `LIKE`、`ILIKE` |
| `InPredicate` | `IN (...)` |
| `BetweenPredicate` | `BETWEEN ... AND ...` |
| `IsNullPredicate` | `IS NULL`、`IS NOT NULL` |
| `LogicalPredicate` | `AND`、`OR`、`NOT` |
| `BinaryExpression` | 二元运算符 |
| `ArithmeticOperation` | `add`、`sub`、`mul`、`div`、`mod`（写作 `+`、`-`、`*`、`/`、`%`） |
| `CaseExpression` | `CASE WHEN ... THEN ... END` |
| `JSONDocumentValue` | JSON 路径，返回文档（`->`） |
| `JSONTextValue` | JSON 路径，返回文本（`->>`） |
| `ArrayValue` | 数组运算符 |

### Mixin 类（运算符重载）

表达式类使用 mixin 提供 Python 运算符重载：

| Mixin | 提供 |
|-------|----------|
| `ComparisonMixin` | `==`、`!=`、`>`、`>=`、`<`、`<=`、`in_()`、`between()`、`is_null()` |
| `ArithmeticMixin` | `+`、`-`、`*`、`/`、`%` |
| `LogicalMixin` | `&`（AND）、`\|`（OR）、`~`（NOT） |
| `StringMixin` | `.like()`、`.ilike()` |
| `TypeCastingMixin` | `.cast()` |
| `AliasableMixin` | `.as_()` |

## {database} 特有的覆盖

{backend} 方言覆盖特定的 `format_*()` 方法，以生成 {database} 兼容的 SQL。

### 标识符引用

不同后端引用标识符的方式不同。方言会透明地处理这一点：

| 后端 | 引用风格 | 示例 |
|---------|--------------|---------|
| MySQL | 反引号 | `` `column_name` `` |
| PostgreSQL | 双引号 | `"column_name"` |
| SQLite | 双引号 | `"column_name"` |

### 参数占位符

占位符风格决定参数值在生成的 SQL 中如何出现。这由方言上的 `get_parameter_placeholder()` 控制：

| 后端 | 占位符 | 示例 |
|---------|------------|---------|
| MySQL | `%s` | `WHERE \`age\` >= %s` |
| PostgreSQL | `%s`（psycopg 会转换为 `$1`、`$2`、...） | `WHERE "age" >= $1` |
| SQLite | `?` | `WHERE "age" >= ?` |

### 类型转换语法

| 后端 | 语法 | 示例 |
|---------|--------|---------|
| 标准 | `CAST(expr AS type)` | `CAST(age AS FLOAT)` |
| PostgreSQL | `expr::type`（也支持 CAST） | `age::float` |
| MySQL | `CAST(expr AS type)` 或 `CONVERT(expr, type)` | `CAST(age AS FLOAT)` |

### 日期/时间函数

| 后端 | 函数 |
|---------|-----------|
| MySQL | `DATE_ADD()`、`DATE_SUB()`、`TIMESTAMPDIFF()`、`DATE_FORMAT()`、`NOW()` |
| PostgreSQL | `+`/`-` 运算符、`DATE_TRUNC()`、`EXTRACT()`、`NOW()`、`CURRENT_TIMESTAMP` |
| SQLite | `DATE()`、`TIME()`、`DATETIME()`、`JULIANDAY()`、`strftime()` |

### 受影响行数

后端在 DML 操作后报告受影响行数的方式各不相同：

| 后端 | INSERT | UPDATE（无变化） | UPDATE（有变化） | UPSERT |
|---------|--------|-------------------|-----------------|--------|
| MySQL | 1 | 0 | 1 | 2（更新时） |
| PostgreSQL | 1 | 0 | 1 | 0（冲突）或 1 |
| SQLite | 1 | 0 | 1 | 1 |

**注意**：PostgreSQL 使用 `RETURNING` 时，即使返回了数据，受影响行数也可能为 0——数据在结果集中，而不在 `cursor.rowcount` 中。

### DML 限制

| 功能 | MySQL | PostgreSQL | SQLite |
|---------|-------|------------|--------|
| RETURNING 子句 | 否 | 是 | 是（3.35.0+） |
| MERGE 语句 | 否 | 是 | 否 |
| FILTER 子句 | 否 | 是 | 是（3.10.0+） |
| UPSERT 语法 | `ON DUPLICATE KEY UPDATE` | `ON CONFLICT ... DO UPDATE` | `ON CONFLICT ... DO UPDATE` |

## {database} 特有的表达式类

除了覆盖核心方法，{backend} 后端还在 `rhosocial.activerecord.backend.impl.{backend}.expression` 中提供自己的表达式类：

<!-- 记录后端特有的表达式类。示例：

### MySQL 特有

| 类 | 用途 |
|-------|---------|
| `MySQLMatchAgainstExpression` | 全文检索 |
| `MySQLLoadDataExpression` | LOAD DATA INFILE |
| `MySQLPartitionClause` | 分区语法 |
| `MySQLJSONExtractExpression` | JSON 函数 |

### PostgreSQL 特有

| 类 | 用途 |
|-------|---------|
| `PostgresAdvisoryLockExpression` | 咨询锁 |
| `PostgresCreatePartitionExpression` | 分区 DDL |
| `PostgresDetachPartitionExpression` | 分离分区 |

-->

## 使用表达式

### 在查询中

```python
# Using core expression classes directly
from rhosocial.activerecord.backend.expression import (
    Column,
    FunctionCall,
    NamedRelationRef,
    QueryStatement,
    StringColumn,
)
from rhosocial.activerecord.backend.expression.objects import Table

# Column references
query = QueryStatement(
    dialect,
    select=[Column(dialect, "id")],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=(StringColumn(dialect, "name") == "Alice"),
)

# Function calls
query = QueryStatement(
    dialect,
    select=[FunctionCall(dialect, "COUNT", Column(dialect, "id"))],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
)
```

### 通过模型代理

```python
from typing import ClassVar

from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.model import ActiveRecord

class User(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "users"

    c: ClassVar[FieldProxy] = FieldProxy()
    id: int
    age: int

User.configure(SQLiteConnectionConfig(database=":memory:"), SQLiteBackend)

# More idiomatic: use model.c proxy
query = User.query().where(User.c.age >= 18)

# This is equivalent — User.c.age returns a Column expression
```

## 另请参阅

- [类型系统](field_types.md) —— DataType 层级与后端特有类型
- [功能支持矩阵](../../../backend/capability-surface.md) —— 完整的兼容性表
- [核心：表达式系统](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/expression)
- [核心：表达式限制](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/expression/limitations)

💡 *AI Prompt:* "表达式系统如何为不同数据库生成不同的 SQL？"
