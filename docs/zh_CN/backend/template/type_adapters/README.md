# 类型适配器

## 概述

类型适配器负责 {database} 数据类型与 Python 类型之间的转换。rhosocial-activerecord 为常见类型提供内置适配器，并允许你为特殊场景创建自定义适配器。

## 架构：类型转换如何工作

rhosocial-activerecord 使用**两层类型系统**在 Python 类型与 SQL 类型之间转换：

### 第 1 层：核心 DataType 层级

核心库在 `rhosocial.activerecord.backend.expression.types` 中定义通用的 `DataType` 类：

```python
from rhosocial.activerecord.backend.expression.types import (
    IntegerType,
    VarCharType,
    BooleanType,
    TimestampType,
    JsonType,
)
```

这些核心类型**与后端无关**——它们定义逻辑类型，而不指定确切的 SQL 语法。

普通的 Python 注解**不会**自动变成核心 `DataType`。把字段声明为 `str`、`int` 或 `bool`，并不说明列的 SQL 类型；没有显式的 `UseSqlType(...)` 时，收集器的 `column_data_type()` 返回 `None`，由之后的方言消费方决定如何处理。要声明类型，就明确写出来：

```python
from typing import Annotated
from rhosocial.activerecord.base import UseSqlType
from rhosocial.activerecord.backend.expression.types import IntegerType

class Order(ActiveRecord):
    quantity: Annotated[int, UseSqlType(IntegerType())]
```

关于收集器做与不做哪些决定，见 [ModelDDLDeclaration 声明](../../../modeling/ddl_source.md)。

### 第 2 层：后端特有的 DataType 子类

每个后端用数据库特有的行为扩展核心类型：

| 后端 | 核心类型 | 后端类型 | 行为 |
|---------|-----------|-------------|----------|
| MySQL | `IntegerType` | `MySQLIntType` | 增加 `AUTO_INCREMENT` |
| PostgreSQL | `IntegerType` | `PostgresSerialType` | 映射为 `SERIAL` |
| PostgreSQL | `UUIDType` | `PostgresUUIDType` | 原生 UUID 类型 |
| PostgreSQL | `JsonBType` | `PostgresJSONBType` | 二进制 JSON |

### 转换流程

```
Python field declaration
    ↓
Core DataType (e.g., IntegerType)
    ↓
DDL derivation copies the instance and binds the dialect node-by-node
    ↓
Backend DataType (e.g., MySQLIntType)
    ↓
Dialect.format_data_type() → generates SQL type string
```

### 类型适配器注册

类型适配器注册 Python 类型与 SQL 类型之间的转换函数：

```python
# Built-in adapters are registered automatically
# Custom adapters extend the mapping for specialized types
```

## 内容

- [类型映射](mapping.md)：{database} 到 Python 的类型转换表
- [自定义适配器](custom.md)：用自定义适配器扩展类型支持
- [时区处理](timezone.md)：时间戳与时区配置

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

- [后端特有功能：字段类型](../backend_specific_features/field_types.md) —— DataType 层级与后端特有类型
- [方言表达式](../backend_specific_features/dialect.md) —— 功能检测与协议系统
- [核心：自定义类型](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/custom_types)

💡 *AI Prompt:* "类型系统如何在 Python 类型与 {database} 类型之间转换？"
