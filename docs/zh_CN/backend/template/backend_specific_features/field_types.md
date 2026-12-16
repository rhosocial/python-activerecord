# 字段类型

## 两层类型系统

rhosocial-activerecord 的类型系统有两层：

1. **核心 DataType 层级** —— `rhosocial.activerecord.backend.expression.types` 中的通用类型类（`IntegerType`、`VarCharType`、`BooleanType` 等）定义通用行为。字段的 Python 注解**不会**自动为你选中某个类型：没有显式的 `UseSqlType(...)` 时，`column_data_type()` 返回 `None`，不会做任何推断。下文的"Python 类型"列是你会用来标注字段的类型，而不是框架执行的映射。

2. **后端特有的 DataType 子类** —— 每个后端用数据库特有的行为扩展核心类型。例如 `MySQLIntType` 增加 AUTO_INCREMENT 支持，`PostgresUUIDType` 映射到 PostgreSQL 的原生 UUID 类型。后端类型位于 `rhosocial.activerecord.backend.impl.{backend}.expression.types`。

## 核心 DataType 层级

以下核心类型在所有后端上可用：

### 数值类型

| 核心类型 | Python 类型 | 参数 | 说明 |
|-----------|-------------|------------|-------------|
| `IntegerType` | `int` | — | 标准整数 |
| `BigIntType` | `int` | — | 大整数 |
| `SmallIntType` | `int` | — | 小整数 |
| `TinyIntType` | `int` | — | 微整数 |
| `FloatType` | `float` | `precision: Optional[int]` | 浮点数，可选二进制精度 |
| `RealType` | `float` | — | 单精度（4 字节） |
| `DoubleType` | `float` | — | 双精度（8 字节） |
| `DecimalType` | `Decimal` | `precision: Optional[int]`、`scale: Optional[int]` | 精确定点数 |

数值类型的 `precision` 与 `scale` 参数控制精确表示：

- `DecimalType(precision=10, scale=2)` —— 总共最多 10 位，小数点后 2 位（如 `99999999.99`）
- `DecimalType(precision=5)` —— 总共最多 5 位，无小数点
- `FloatType(precision=24)` —— 单精度（24 位尾数）
- `FloatType(precision=53)` —— 双精度（53 位尾数）

```python
from rhosocial.activerecord.backend.expression.types.numeric import DecimalType

# DECIMAL(10, 2) — price with 2 decimal places
price_type = DecimalType(precision=10, scale=2)

# DECIMAL(5) — quantity, no decimals
quantity_type = DecimalType(precision=5)
```

### 字符串类型

| 核心类型 | Python 类型 | 参数 | 说明 |
|-----------|-------------|------------|-------------|
| `CharType` | `str` | `length: Optional[int]` | 定长字符串 |
| `VarCharType` | `str` | `length: Optional[int]` | 变长字符串 |
| `TextType` | `str` | — | 不限长度的文本 |

`length` 参数控制最大字符串长度：

- `VarCharType(length=255)` —— VARCHAR(255)
- `CharType(length=10)` —— CHAR(10)
- `VarCharType()` —— VARCHAR（无显式限制，使用数据库默认值）

```python
from rhosocial.activerecord.backend.expression.types.string import VarCharType

# VARCHAR(100) — username
username_type = VarCharType(length=100)

# VARCHAR — no explicit limit
email_type = VarCharType()
```

### 枚举类型

| 核心类型 | Python 类型 | 参数 | 说明 |
|-----------|-------------|------------|-------------|
| `EnumType` | `str` | `values: List[str]`（必填） | 枚举字符串值 |

`EnumType(values=['S', 'M', 'L'])` —— 在 MySQL/MariaDB 上是原生 ENUM；没有原生 ENUM 类型的后端会通过 `suggest_substitute_types()` 建议替代方案（返回 `SubstituteTypeSuggestion(mapping=...)`，例如 SQLite 建议使用文本）。

### 布尔类型

| 核心类型 | Python 类型 | 说明 |
|-----------|-------------|-------------|
| `BooleanType` | `bool` | 布尔值 |

### 日期/时间类型

| 核心类型 | Python 类型 | 参数 | 说明 |
|-----------|-------------|------------|-------------|
| `DateType` | `date` | — | 仅日期（年-月-日） |
| `TimeType` | `time` | `precision: Optional[int]` | 仅时间，秒的小数精度 |
| `TimeTzType` | `time` | `precision: Optional[int]` | 带时区的时间 |
| `DateTimeType` | `datetime` | `precision: Optional[int]` | 日期 + 时间（MySQL/SQLite） |
| `TimestampType` | `datetime` | `precision: Optional[int]` | 时间戳（SQL 标准） |
| `TimestampTzType` | `datetime` | `precision: Optional[int]` | 带时区的时间戳 |
| `IntervalType` | — | `fields: Optional[IntervalQualifier]` | 时间跨度；`fields` 是精度粒度，取自封闭词表 |

时间类型的 `precision` 参数控制亚秒精度（0-9 位）：

- `TimestampType(precision=0)` —— TIMESTAMP（无小数秒）
- `TimestampType(precision=6)` —— TIMESTAMP(6)（微秒精度，默认）
- `TimestampType(precision=3)` —— TIMESTAMP(3)（毫秒精度）

```python
from rhosocial.activerecord.backend.expression.types.datetime_ import TimestampType

# TIMESTAMP — no fractional seconds
ts_type = TimestampType(precision=0)

# TIMESTAMP(6) — microsecond precision
ts_micro_type = TimestampType(precision=6)
```

`IntervalType.fields` 是一个**封闭词表**，而不是任意字符串，因为
它进入 DDL 的位置无法接受绑定参数：

```python
from rhosocial.activerecord.backend.expression.types import (
    INTERVAL_QUALIFIERS,
    IntervalQualifier,
    IntervalType,
)

# The thirteen SQL:2016 qualifiers: one field, or one field TO a later one,
# each optionally with a leading precision.
IntervalType(dialect, fields="YEAR TO MONTH")      # INTERVAL YEAR TO MONTH
IntervalType(dialect, fields="DAY(2) TO SECOND(6)")  # INTERVAL DAY(2) TO SECOND(6)
IntervalType(dialect)                              # unqualified INTERVAL

# Anything else is refused, and the message names both the value and the set.
IntervalType(dialect, fields="DAY TO SECOND); DROP TABLE t--")
# InvalidIntervalQualifierError: 'DAY TO SECOND); DROP TABLE t--' is not a SQL
# interval qualifier. ... DAY TO SECOND, DAY TO HOUR, ...

# ``fields`` holds an IntervalQualifier, a ``str``, so it still renders as itself.
isinstance(IntervalQualifier("YEAR TO MONTH"), str)  # True
```

### 二进制类型

| 核心类型 | Python 类型 | 参数 | 说明 |
|-----------|-------------|------------|-------------|
| `BinaryType` | `bytes` | `length: Optional[int]` | 定长二进制 |
| `VarBinaryType` | `bytes` | `length: Optional[int]` | 变长二进制 |
| `BlobType` | `bytes` | — | 二进制大对象 |

### JSON 类型

| 核心类型 | Python 类型 | 说明 |
|-----------|-------------|-------------|
| `JsonType` | `dict` | JSON |
| `JsonBType` | `dict` | 二进制 JSON（PostgreSQL 特有） |

### 其他类型

| 核心类型 | Python 类型 | 说明 |
|-----------|-------------|-------------|
| `UUIDType` | `UUID` | UUID |
| `ArrayType` | `list` | 数组 |

### 自动映射

定义模型时，Python 类型会自动映射到核心 DataType：

```python
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.base import FieldProxy
from typing import ClassVar


class User(ActiveRecord):
    id: int | None = None        # maps to IntegerType
    name: str                     # maps to VarCharType
    email: str                    # maps to VarCharType
    age: int                      # maps to IntegerType
    balance: float                # maps to FloatType
    is_active: bool               # maps to BooleanType
    metadata: dict                # maps to JsonType

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls) -> str:
        return 'users'
```

## {database} 特有的 DataType 子类

{backend} 后端用 {database} 特有的行为扩展核心类型，并添加核心类型中没有对应项的类型。

### MySQL 特有类型

| 类型 | 继承自 | 说明 |
|------|---------|-------------|
| `MySQLIntType` | `IntegerType` | 支持 AUTO_INCREMENT |
| `MySQLEnumType` | — | ENUM 列，带整数存储优化 |
| `MySQLSetType` | — | SET 类型 |
| `MySQLVectorType` | — | MySQL 9.0+ 向量操作 |
| `MySQLGeometryType` | — | 空间数据 |

### PostgreSQL 特有类型

| 类型 | 继承自 | 说明 |
|------|---------|-------------|
| `PostgresSerialType` | `IntegerType` | SERIAL 自增 |
| `PostgresBigSerialType` | `BigIntType` | BIGSERIAL 自增 |
| `PostgresUUIDType` | `UUIDType` | 原生 UUID |
| `PostgresByteaType` | `BlobType` | 二进制数据 |
| `PostgresInetType` | — | IP 地址 |
| `PostgresJSONBType` | `JsonBType` | 二进制 JSON |
| `PostgresTSVectorType` | — | 全文检索向量 |
| `PostgresHstoreType` | — | 键值存储 |
| `PostgresArrayType` | `ArrayType` | 原生数组 |

### 哪些后端支持 JSON？

| 后端 | JSON 支持 | 备注 |
|---------|-------------|-------|
| MySQL | 是（5.7.8+） | JSON 类型，`->`、`->>` 运算符 |
| PostgreSQL | 是 | JSON 与 JSONB 类型，丰富的运算符集 |
| SQLite | 是（3.38.0+ 或 JSON1 扩展） | JSON 类型，`->`、`->>` 运算符 |
| SQL Server | 是（2016+） | JSON 函数，`OPENJSON` |

### 哪些后端支持数组？

| 后端 | 数组支持 | 备注 |
|---------|-------------|-------|
| MySQL | 否 | — |
| PostgreSQL | 是 | 原生数组类型，`ARRAY[]` 语法 |
| SQLite | 否 | — |
| SQL Server | 否 | — |

## 类型常量

{database} 为 DDL 操作提供类型常量，位于 `rhosocial.activerecord.backend.impl.{backend}.types`：

```python
from rhosocial.activerecord.backend.impl.{backend}.types import (
    {DB}_INTEGER,
    {DB}_BIGINT,
    {DB}_VARCHAR,
    {DB}_TEXT,
    {DB}_BOOLEAN,
    {DB}_JSON,
    # ... more types
)
```

## 使用后端特有类型

要使用 {database} 特有的类型，请从后端的类型模块导入：

<!-- 记录如何在模型中使用后端特有类型。示例：

```python
from rhosocial.activerecord.backend.impl.{backend}.types import {DB}_ENUM

class Order(ActiveRecord):
    status: str = Field(..., enum=['pending', 'shipped', 'delivered'])
```

-->

## 检查类型支持

你可以在运行时检查后端是否支持某个类型：

```python
from rhosocial.activerecord.backend.dialect.protocols import JSONSupport, ArraySupport

dialect = backend.dialect

# Check JSON support
if isinstance(dialect, JSONSupport) and dialect.supports_json_type():
    # JSON type is available
    ...

# Check array support
if isinstance(dialect, ArraySupport) and dialect.supports_array_type():
    # Array type is available
    ...
```

## 另请参阅

- [类型适配器](../type_adapters/README.md) —— {database} 与 Python 之间的类型映射
- [方言表达式](dialect.md) —— 功能检测与协议系统
- [核心：自定义类型](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/custom_types)

💡 *AI Prompt:* "rhosocial-activerecord 中有哪些 {database} 特有的类型可用？"
