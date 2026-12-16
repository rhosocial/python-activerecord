# 自定义表达式

## 概述

rhosocial-activerecord 的表达式系统是可扩展的。你可以为核心表达式库未覆盖的数据库特有 SQL 语法创建自定义表达式类。

## 表达式设计原则

在创建自定义表达式之前，请先理解这些核心原则：

### 1. 表达式是声明式的，不是命令式的

表达式实例**收集所有影响 SQL 生成的参数**。它是数据容器，不是 SQL 生成器。表达式本身不产出 SQL——它委托给方言的格式化函数。

```python
# This expression collects parameters, not generates SQL
expr = ComparisonPredicate(dialect, column, operator='>=', value=parameter)
# expr.dialect, expr.column, expr.operator, expr.value are all stored
```

### 2. 委托给方言

调用 `to_sql()` 时，表达式委托给所绑定方言的 `format_*()` 方法。方言根据以下因素决定实际的 SQL 语法：
- 后端类型（MySQL、PostgreSQL、SQLite 等）
- 方言版本（如 MySQL 5.7 与 8.0）
- 功能开关（如 `supports_returning_insert()`）
- 表达式的参数

你永远不需要自己写这层委托：`to_sql()` **在 `BaseExpression` 中只实现一次**，并解析你的类声明的 `format_method` 名称：

```python
class MyExpression(SQLValue):
    @property
    def format_method(self) -> str:
        # to_sql() resolves this name on the bound dialect and calls
        # dialect.format_my_expression(self) — the dialect decides the SQL.
        return "format_my_expression"
```

### 3. DataType 也是表达式

DataType 类与其他表达式一样继承自 `BaseExpression`。它们遵循相同的委托模式：`to_sql()` 调用 `dialect.format_data_type(self)`。这意味着 DataType 享有与其他表达式相同的可扩展性。

### 4. 序列化支持

由于表达式实例收集了所有影响 SQL 生成的参数，它们可以被**序列化**（如转为 JSON）并**反序列化**回来。这支持：
- 缓存查询计划
- 跨进程传输查询
- 存储查询定义以供稍后执行

序列化往返会保留重新生成 SQL 所需的全部信息。

### 5. 组合优于继承

表达式通过组合 mixin 获得能力，而不是通过深层继承层级。`DistanceExpression` 可以混入 `ComparisonMixin` 来获得比较运算符，而无需继承自某个"可比较表达式"基类。

## 表达式基类

所有表达式都继承自 `rhosocial.activerecord.backend.expression.bases.bases` 中的以下基类之一：

| 基类 | 用途 | 使用场景 |
|-----------|---------|----------|
| `SQLValue` | 返回非布尔值（整数、字符串、日期等） | 创建函数调用或计算值 |
| `SQLPredicate` | 返回布尔值 | 创建条件或过滤器 |

两者都通过统一的 `to_sql()` 渲染——你的子类只需声明 `format_method` 名称；方言中对应的 `format_*()` 方法返回 `(sql_string, params_tuple)`。

## 创建自定义值表达式

对于产出值的表达式，继承 `SQLValue`：

```python
from rhosocial.activerecord.backend.expression.bases.bases import SQLValue, SQLQueryAndParams


class RegexMatchExpression(SQLValue):
    """Custom expression: column REGEXP pattern."""

    def __init__(self, dialect, column, pattern):
        super().__init__(dialect)
        self._column = column
        self._pattern = pattern

    @property
    def format_method(self) -> str:
        return "format_regex_match"
```

渲染逻辑放在方言上：

```python
class RegexMatchDialectMixin:
    def format_regex_match(self, expr: RegexMatchExpression) -> SQLQueryAndParams:
        col_sql, col_params = expr.column.to_sql()
        return f"{col_sql} REGEXP ?", col_params + (expr.pattern,)
```

用法：

```python
# Assuming User.c.name is a Column expression
expr = RegexMatchExpression(dialect, User.c.name, r'^admin.*')
query = User.query().where(expr)
```

## 创建自定义谓词

对于产出布尔值的表达式，继承 `SQLPredicate`：

```python
from rhosocial.activerecord.backend.expression.bases.bases import SQLPredicate, SQLQueryAndParams


class FuzzyMatchPredicate(SQLPredicate):
    """Custom predicate: column FUZZY_MATCH pattern."""

    def __init__(self, dialect, column, pattern, threshold=0.8):
        super().__init__(dialect)
        self._column = column
        self._pattern = pattern
        self._threshold = threshold

    @property
    def format_method(self) -> str:
        return "format_fuzzy_match"
```

渲染逻辑放在方言上：

```python
class FuzzyMatchDialectMixin:
    def format_fuzzy_match(self, expr: FuzzyMatchPredicate) -> SQLQueryAndParams:
        col_sql, col_params = expr.column.to_sql()
        return (
            f"{col_sql} FUZZY_MATCH(?, ?)",
            col_params + (expr.pattern, expr.threshold),
        )
```

## 添加运算符支持

表达式类通过组合 `rhosocial.activerecord.backend.expression.bases.mixins` 中的 mixin 来获得运算符：

| Mixin | 提供 |
|-------|----------|
| `ComparisonMixin` | `==`、`!=`、`>`、`>=`、`<`、`<=`、`is_null()`、`in_()`、`between()` |
| `ArithmeticMixin` | `+`、`-`、`*`、`/`、`%` |
| `LogicalMixin` | `&`（AND）、`\|`（OR）、`~`（NOT） |
| `StringMixin` | `.like()`、`.ilike()` |
| `AliasableMixin` | `.as_()` 别名 |
| `TypeCastingMixin` | `.cast()` |

带运算符支持的示例：

```python
from rhosocial.activerecord.backend.expression.bases.bases import SQLValue
from rhosocial.activerecord.backend.expression.bases.mixins import ArithmeticMixin, ComparisonMixin


class DistanceExpression(ArithmeticMixin, ComparisonMixin, SQLValue):
    """Custom expression: ST_Distance(col1, col2)."""

    def __init__(self, dialect, col1, col2):
        super().__init__(dialect)
        self._col1 = col1
        self._col2 = col2

    @property
    def format_method(self) -> str:
        return "format_st_distance"
```

渲染逻辑放在方言上：

```python
from rhosocial.activerecord.backend.expression.bases.bases import SQLQueryAndParams


class DistanceDialectMixin:
    def format_st_distance(self, expr: DistanceExpression) -> SQLQueryAndParams:
        sql1, params1 = expr.col1.to_sql()
        sql2, params2 = expr.col2.to_sql()
        return f"ST_Distance({sql1}, {sql2})", params1 + params2
```

现在就可以使用比较运算符了：

```python
# Find users within 10km
distance = DistanceExpression(dialect, User.c.location, Parameter(dialect, target_location))
query = User.query().where(distance < 10000)
```

## 委托给方言

委托是**唯一**的渲染机制：表达式类声明格式化方法名，方言实现它。这让不同后端可以产出不同的 SQL：

```python
class MyCustomExpression(SQLValue):
    @property
    def format_method(self) -> str:
        # to_sql() resolves this on the bound dialect and calls
        # dialect.format_my_custom_expression(self)
        return "format_my_custom_expression"
```

然后在你的自定义方言 mixin 中：

```python
class MyCustomDialectMixin:
    def format_my_custom_expression(self, expr) -> SQLQueryAndParams:
        sql, params = expr.inner.to_sql()
        # MySQL syntax
        return f"MY_FUNC({sql})", params
```

## 在查询中使用

### 直接构造

```python
expr = RegexMatchExpression(dialect, User.c.name, r'^admin.*')
query = User.query().where(expr)
```

### 作为模型方法（推荐）

把表达式包装进模型方法，API 更干净：

```python
class User(ActiveRecord):
    name: str

    @classmethod
    def table_name(cls) -> str:
        return 'users'

    @classmethod
    def regex_match(cls, column, pattern):
        """Create a REGEXP match expression."""
        return RegexMatchExpression(cls.backend().dialect, column, pattern)

# Usage
query = User.query().where(User.regex_match(User.c.name, r'^admin.*'))
```

## 另请参阅

- [方言表达式](../backend_specific_features/dialect.md) —— 表达式系统架构
- [自定义数据类型](custom_types.md) —— 定义新的 DataType 子类
- [核心：表达式基类](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/expression)

💡 *AI Prompt:* "如何为数据库特有的函数创建自定义表达式？"
