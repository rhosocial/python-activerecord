# 表达式系统 (Expression System)

表达式系统提供了一种与数据库无关的方式，使用 Python 对象构建 SQL。它处理 SQL 生成、参数绑定和方言特定的差异。

## 设计目标：封装所有 SQL 语义

表达式系统的根本目标是**用 Python 对象完整封装 SQL 的所有语义**——从最简单的 `SELECT`、`INSERT`，到窗口函数、CTE、JSON 操作，再到各类数据类型与后端私有语法。

`to_sql()` 是唯一的生产入口：任何表达式都可以独立调用 `to_sql()` 生成 `(SQL 字符串, 参数元组)`，无需经过完整查询编译。这意味着：

- 每个表达式对象都是**自包含**的：它持有构建该 SQL 片段所需的全部信息
- 表达式可以自由**组合**（嵌套、按位运算符、链式调用）
- 表达式可以脱离任何后端独立测试，也可以在绑定方言后直接生成可执行 SQL

## 设计哲学：通用与特定后端

表达式系统是**通用（core）与特定后端（backend-specific）两层结构**。

### 原则一：广泛覆盖，节省后端工作量

通用层（`rhosocial.activerecord.backend.expression` 与 `backend.dialect`）力求**尽可能广泛地覆盖 SQL 标准语义**。对于绝大多数数据库都能以标准方式表达的语法，框架在通用层一次性实现，后端包**无需重复实现**即可获得这些能力。

这带来的直接收益是：

- 后端作者只需关注**方言差异**，而非重新实现通用语义
- 新后端接入成本大幅降低——大部分表达式能力开箱即用
- 用户学习成本低：通用 API 在所有后端的用法一致

### 原则二：尊重后端实际

通用覆盖不是「一刀切」。每个数据库都有自身独有的语法与能力边界，通用层**绝不强加**统一语义：

- **严格忠实渲染**：方言只渲染它原生支持的声明，遇到不支持的情况**直接报错并给出指引**，绝不静默替换为近似语义（例如在 PostgreSQL 上声明通用自增类型会报错并指向 `PostgresSerialType`）
- **能力协商**：方言通过协议（Protocols）与能力查询方法暴露自身支持范围（如 `supports_window_functions()`），用户可在运行时检测
- **特定后端扩展**：通用层无法覆盖的私有语法，由后端包提供**以后端名为前缀**的特定表达式（见下）

### 原则三：特定后端表达式以后端名为前缀

后端特定表达式（以及特定协议、混入、类型）**必须以该后端名称作为前缀**，例如：

| 后端 | 特定表达式/类型示例 |
|------|--------------------|
| MySQL | `MySQLVectorType`、`MySQLEnumType` |
| PostgreSQL | `PostgresSerialType`、`PostgresTSVectorType` |
| SQLite | `SQLiteIntegerType`、`SQLiteBlobType` |

命名约定保障了可读性、可发现性与隔离性：用户一眼即可分辨「这是通用能力还是某后端的私有能力」，且不同后端的扩展不会相互冲突。

> **相关约定**：方言协议的命名遵循相同原则——通用协议（如 `WindowFunctionSupport`）无前缀，后端特定协议（如 `PostgresPartitionSupport`、`MySQLFullTextSearchSupport`）必须有后端前缀。详见[自定义后端](../custom_backend.md)。

## 主要特性

- **逐节点方言绑定**: 每个表达式单独绑定方言——方言是约定俗成的第一个构造参数（可选，默认 `None`，允许推迟赋值）。`dialect` setter 只影响被赋值的节点本身，不会向子表达式传播
- **无状态渲染**: `to_sql()` 无参数，读取节点自身绑定的方言、就地渲染现有的树——没有重建、没有副本。未绑定方言即渲染会抛出 `ValueError`（fail-fast 护栏）
- **直接 SQL 生成**: 从表达式到 SQL 只需 2 步——在绑定的方言上解析该类声明的 `format_method` 并调用格式化函数——避免了多层编译架构
- **灵活的片段生成**: 任何表达式都可以独立调用 `to_sql()` 生成 SQL 片段，不像某些系统需要完整查询编译
- **用户控制**: 用户完全控制何时以及如何生成 SQL，没有隐藏的自动行为
- **显式优于隐式**: 没有隐藏的状态管理、自动编译或复杂的对象生命周期跟踪
- **无隐藏行为**: 没有自动刷新或隐藏的数据库操作，不像某些系统有自动会话管理

## 序列化与反序列化

由于**所有表达式都是类定义**，且在实例化时**收集了全部参数**，因此表达式对象天然具备**序列化 / 反序列化**的能力——这是「自包含」设计原则的直接推论。

表达式可序列化为三种形态，并可从这些形态还原为等价的表达式对象：

| 形态 | 入口 | 说明 |
|------|------|------|
| 字典（spec） | `serialize(expr)` / `deserialize(spec)` | JSON 兼容字典结构 |
| JSON 字符串 | `serialize_json(expr, default=None)` / `deserialize_json(s, registry=None, object_hook=None)` | 便于网络传输与存储 |
| XML | `serialize_xml(expr)` / `deserialize_xml(payload)` | 便于跨语言系统互操作 |

要点：

- **方言不参与序列化**：方言属于渲染，不属于读取——重建出的树在调用 `to_sql(dialect)` 之前不绑定方言。读侧接收的是**注册表**（`ExpressionRegistry`，一张 `kind -> 全限定类名` 的表）：`registry=None` 表示 `CORE_EXPRESSION_REGISTRY`，后端自有的 kind 需要该后端发布的常量（如 `SQLITE_EXPRESSION_REGISTRY`）
- 工件里的一切都是普通 JSON：节点是 `{kind, params}`，`params` 里的取值是标量、数组、对象或嵌套节点。**没有任何标记**——读方不需要被告知该对什么派发，而这正是同一份工件能在各语言间逐字节一致的原因。`Parameter` 承载的值原样出行（`{"kind": "parameter", "params": {"value": <宿主值>, "inline": false}}`），不加类型名；能否被 `json.dumps` 写出是值类型自己的契约，不是序列化器规则
- JSON 钩子是可选且归调用方所有：`serialize_json(expr, default=...)` 把 `default` 转发给 `json.dumps`，`deserialize_json(text, object_hook=...)` 把 `object_hook` 转发给 `json.loads`；编解码器本身不用钩子，裸 `{kind, params}` 节点凭形状被认出
- 序列化使表达式可以**跨进程、跨机器、跨语言**传递，为查询模板化、缓存与分布式场景提供基础

> 序列化的完整规范（工件格式、值原样携带的契约、安全考虑与注册表机制）见 [表达式序列化](serialization.md)，自定义表达式接入序列化见[扩展指南](extending.md)。

## 源码布局：规范命名空间

核心与每个具体后端都把表达式定义放在同一组一级名字之下。命名空间可以是目录，也可以是同名文件——只约束一级名字——且同名不得同时以目录和文件出现：

```
functions      objects        sources        statements      types
predicates     query_parts    operators      value_types     column_types
introspection
```

`bases/` 与它们并列，属于基础设施：里面是抽象基类和混入，不是具体表达式节点，因此不算第十二个族。新节点按**族**归位——某个方言专属函数进 `functions/`，元数据查询进 `introspection/`——不要按特性新建顶层名字（如 `json`、`vector`）。重导出保证 `from rhosocial.activerecord.backend.expression import X` 继续可用；**使用**表达式的代码应从命名空间包导入（`from ...expression.statements import X`），而不是具体模块路径，这样族内文件移动不会波及调用方。

想知道到底有哪些表达式——也就是编解码器承诺能往返的 kind——打印注册表即可，见[有哪些表达式](serialization.md#有哪些表达式)。

## 模块 (Modules)

- [**核心 (Core)**](core.md): 基类、协议、混入 (Mixins) 和基础运算符。
- [**语句 (Statements)**](statements.md): 顶层 SQL 语句 (SELECT, INSERT, UPDATE, DELETE, MERGE 等)。
- [**子句 (Clauses)**](clauses.md): 查询组件，如 WHERE, JOIN, GROUP BY, ORDER BY。
- [**谓词 (Predicates)**](predicates.md): 用于过滤的布尔表达式 (比较, 逻辑运算, LIKE, IN 等)。
- [**函数 (Functions)**](functions.md): SQL 函数构建器 (COUNT, SUM, 字符串函数等)。
- [**数据类型 (Data Types)**](types.md): 通用与后端特定数据类型，及二者的配合关系。
- [**高级功能 (Advanced)**](advanced.md): 高级特性，如窗口函数, CTE, JSON 操作和图查询。

## 使用概览 (Usage Overview)

表达式系统允许您以编程方式组合查询：

```python
from rhosocial.activerecord.backend.expression import (
    QueryStatement, NamedRelationRef, Column, IntegerColumn
)
from rhosocial.activerecord.backend.expression.objects import Table

# SELECT name, age FROM users WHERE age >= 18
query = QueryStatement(
    dialect,
    select=[Column(dialect, "name"), Column(dialect, "age")],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=IntegerColumn(dialect, "age") >= 18
)
sql, params = query.to_sql()
# sql: 'SELECT "name", "age" FROM "users" WHERE "age" >= ?'
# params: (18,)
```