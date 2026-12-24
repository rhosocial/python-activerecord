# 查询解释接口 (Query Explain Interface)

`explain()` 接口提供了一种结构化的方式，对数据库后端执行 `EXPLAIN` 语句，并获得带类型、针对具体后端的结果对象。它主要用于查询分析、性能调试和索引使用验证。

## 概述

解释系统通过 `backend.explain(expression, options)` 直接访问，提供：

- **字节码分析**（SQLite）：检查 SQLite 为查询编译的虚拟机程序
- **查询计划分析**：获取查询策略的人类可读描述
- **索引使用检测**：自动判断查询是否进行全表扫描、使用回表索引，或受益于覆盖索引
- **类型化结果**：后端专属的 `pydantic.BaseModel` 结果对象，而非原始字典
- **同步/异步对等**：同步与异步后端具有完全相同的 API 形态

## 架构设计

### 模块结构

```
backend/explain/
├── __init__.py          # 模块导出
├── types.py             # BaseExplainResult 基类
├── protocols.py         # 同步和异步协议定义
└── backend_mixin.py     # SyncExplainBackendMixin / AsyncExplainBackendMixin

backend/impl/sqlite/explain/
├── __init__.py          # SQLite explain 导出
└── types.py             # SQLite 专属结果行和结果类
```

### 同步/异步分离

解释系统遵循项目的同步/异步对等原则，协议和混入类严格分离：

| 类 | 作用 |
|----|------|
| `SyncExplainBackendProtocol` | 同步后端的运行时可检查协议 |
| `AsyncExplainBackendProtocol` | 异步后端的运行时可检查协议 |
| `SyncExplainBackendMixin` | 通过 `fetch_all()` 实现同步 `explain()` 的混入类 |
| `AsyncExplainBackendMixin` | 通过 `await fetch_all()` 实现异步 `explain()` 的混入类 |
| `_ExplainMixinBase` | 共享非 I/O 逻辑：SQL 构建和 `_parse_explain_result()` 钩子 |

### 结果基类

所有解释结果均继承自 `BaseExplainResult`，它是普通的 `pydantic.BaseModel`（而非 `ActiveRecord`）：

```python
from rhosocial.activerecord.backend.explain.types import BaseExplainResult

# 每个解释结果都携带的模型字段
for name, field in BaseExplainResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

使用 `pydantic.BaseModel` 可避免后端层对 ActiveRecord 模型层的反向依赖。

## 基本用法

### 解释一条查询（同步）

```python
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainResult
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, IntegerColumn, NamedRelationRef, QueryStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

dialect = SQLiteDialect()
backend = SQLiteBackend(database=":memory:")
backend.connect()
backend.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")

# 获取类型化查询的字节码解释
expr = QueryStatement(
    dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
    where=(IntegerColumn(dialect, "id") == 1),
)
result = backend.explain(expr)

assert isinstance(result, SQLiteExplainResult)
print(f"SQL:  {result.sql}")
print(f"耗时: {result.duration * 1000:.2f} ms")
for row in result.rows:
    print(f"  {row.addr:>4}  {row.opcode:<18}  {row.p1:>4}  {row.p2:>4}  {row.comment or ''}")
```

### 使用表达式构建器

可以传入任何 `BaseExpression`（`ExplainStatement` 本身除外，`explain()` 会在内部用它包裹传入的表达式）：

```python
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, NamedRelationRef, QueryStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table

query = QueryStatement(
    dialect,
    select=[AllColumnsWildcard(dialect)],
    from_=NamedRelationRef(dialect, Table(dialect, "users")),
)
result = backend.explain(query)
```

### EXPLAIN QUERY PLAN

传入 `ExplainOptions(type=ExplainType.QUERY_PLAN)` 可获取查询策略而非字节码：

```python
from rhosocial.activerecord.backend.expression.statements import (
    ExplainOptions, ExplainType,
)
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainQueryPlanResult

opts = ExplainOptions(type=ExplainType.QUERY_PLAN)
result = backend.explain(query, opts)

assert isinstance(result, SQLiteExplainQueryPlanResult)
for row in result.rows:
    print(f"  {row.detail}")
```

### 异步 API

```python
import asyncio

from rhosocial.activerecord.backend.impl.sqlite.backend import AsyncSQLiteBackend

async_backend = AsyncSQLiteBackend(database=":memory:")


async def main():
    await async_backend.connect()
    await async_backend.execute(
        "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)"
    )

    result = await async_backend.explain(query)        # 字节码
    result = await async_backend.explain(query, opts)  # 查询计划
    await async_backend.disconnect()


asyncio.run(main())
```

## SQLite 结果类型

SQLite 根据 EXPLAIN 模式的不同，输出的列格式完全不同。后端为每种模式返回专属的类型化对象。

### SQLiteExplainResult（字节码）

由普通 `EXPLAIN <stmt>` 返回。每行代表一条 VDBE（Virtual DataBase Engine，虚拟数据库引擎）指令：

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainRow

# addr: 程序计数器地址；opcode: 指令名称
# p1: 第一操作数（通常是游标编号）
# p2: 第二操作数（通常是 B 树页号或跳转目标）
# p3: 第三操作数；p4: 可选的字符串或 blob 操作数
# p5: 标志位掩码；comment: 人类可读的注释
for name, field in SQLiteExplainRow.model_fields.items():
    print(f"{name}: {field.annotation}")
```

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainResult

for name, field in SQLiteExplainResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

#### 核心操作码说明

对查询分析最重要的操作码：

| 操作码 | 含义 |
|--------|------|
| `OpenRead` | 在 B 树（表或索引）上打开一个游标 |
| `Rewind` | 将游标移到第一行（全表扫描的开始） |
| `Next` | 将游标推进到下一行 |
| `SeekGE` / `SeekGT` / `SeekLE` / `SeekLT` / `SeekEQ` | 使用键比较在索引上定位游标 |
| `DeferredSeek` | 延迟移动主表游标，直到实际需要某列时才访问 |
| `IdxRowid` | 从当前索引游标读取 rowid |
| `Column` | 从游标读取列值 |

### SQLiteExplainQueryPlanResult（查询计划）

由 `EXPLAIN QUERY PLAN <stmt>` 返回。每行描述查询策略中的一个步骤：

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import SQLiteExplainQueryPlanRow

# id: 行标识符（用于构建树形结构）
# parent: 父行 id（0 表示顶层）
# notused: 保留字段（当前 SQLite 版本始终为 0）
# detail: 该步骤的人类可读描述
for name, field in SQLiteExplainQueryPlanRow.model_fields.items():
    print(f"{name}: {field.annotation}")
```

```python
from rhosocial.activerecord.backend.impl.sqlite.explain import (
    SQLiteExplainQueryPlanResult,
)

for name, field in SQLiteExplainQueryPlanResult.model_fields.items():
    print(f"{name}: {field.annotation}")
```

`detail` 文本中使用 `SCAN`、`SEARCH`、`USING (COVERING) INDEX` 等关键词，直接反映查询策略。

## 索引使用分析

`SQLiteExplainResult` 和 `SQLiteExplainQueryPlanResult` 均内置了索引使用检测工具。

### `analyze_index_usage()`

返回 `IndexUsage` 枚举成员（共享枚举，可从
`rhosocial.activerecord.backend.explain` 导入），按计划步骤分类；其字符串值为
以下四个标签之一：

| 标签 | 含义 |
|------|------|
| `IndexUsage.FULL_SCAN`（`"full_scan"`） | 未使用索引，扫描所有行 |
| `IndexUsage.INDEX_WITH_LOOKUP`（`"index_with_lookup"`） | 使用索引定位行，但仍需访问主表获取非索引列（回表） |
| `IndexUsage.COVERING_INDEX`（`"covering_index"`） | 覆盖索引满足查询，无需任何主表访问 |
| `IndexUsage.UNKNOWN`（`"unknown"`） | 计划无法分类（复杂多表查询或未来的 SQLite 版本） |

由于 `IndexUsage` 继承自 `str`，与历史字符串标签的比较仍然成立。

### 便捷属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `is_full_scan` | `bool` | 未使用索引时为 `True` |
| `is_index_used` | `bool` | 使用了任意索引时为 `True` |
| `is_covering_index` | `bool` | 使用覆盖索引（无主表访问）时为 `True` |

### 示例：诊断索引使用情况

```python
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard, Column, IntegerColumn, NamedRelationRef, QueryStatement,
    StringColumn,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ExplainOptions, ExplainType,
)

backend.execute(
    "CREATE TABLE IF NOT EXISTS orders "
    "(id INTEGER PRIMARY KEY, status TEXT, total REAL)"
)
backend.execute("CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status)")
backend.execute(
    "CREATE TABLE IF NOT EXISTS order_items "
    "(id INTEGER PRIMARY KEY, order_id INTEGER, sku TEXT)"
)
backend.execute(
    "CREATE INDEX IF NOT EXISTS idx_order_items_order_sku "
    "ON order_items (order_id, sku)"
)

queries = {
    "全表扫描": QueryStatement(
        dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
    ),
    "索引回表": QueryStatement(
        dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=NamedRelationRef(dialect, Table(dialect, "orders")),
        where=(StringColumn(dialect, "status") == "pending"),
    ),
    "覆盖索引": QueryStatement(
        dialect,
        select=[Column(dialect, "sku")],
        from_=NamedRelationRef(dialect, Table(dialect, "order_items")),
        where=(IntegerColumn(dialect, "order_id") == 1),
    ),
}

for label, query in queries.items():
    # 字节码分析
    result = backend.explain(query)
    print(f"{label}: {result.analyze_index_usage()}")
    print(f"  is_full_scan={result.is_full_scan}, "
          f"is_index_used={result.is_index_used}, "
          f"is_covering_index={result.is_covering_index}")

    # 查询计划分析（具备相同属性）
    plan = backend.explain(
        query,
        ExplainOptions(type=ExplainType.QUERY_PLAN),
    )
    for row in plan.rows:
        print(f"  plan: {row.detail}")
```

#### 解读字节码模式

**全表扫描** — 主表上只有一个 `OpenRead` 游标，没有任何 seek 操作码：

```
OpenRead  p1=0  p2=<table root>   # 打开表 B 树
Rewind    p1=0                     # 从头开始
Ne        ...                      # 逐行比较
Next      p1=0                     # 移到下一行
```

**索引回表** — 两个 `OpenRead` 游标（主表 + 索引），存在 seek 操作码：

```
OpenRead  p1=0  p2=<table root>          # 主表游标
OpenRead  p1=1  p2=<index root>  p5=2    # 索引游标（OPFLAG_SEEKEQ）
SeekGE    p1=1  ...                       # 在索引上定位
IdxGT     p1=1  ...                       # 范围边界检查
DeferredSeek p1=1                         # 延迟主表访问
IdxRowid  p1=1                            # 从索引获取 rowid
Column    p1=0  ...                       # 从主表读取剩余列（回表）
```

**覆盖索引** — 只有一个 `OpenRead` 游标指向索引，所有 `Column` 读取均使用索引游标：

```
OpenRead  p1=1  p2=<index root>  p4=k(n,,)  # 只打开索引游标
SeekGE    p1=1  ...                           # 在索引上定位
IdxGT     p1=1  ...                           # 范围边界
Column    p1=1  p2=<col>                      # 直接从索引读取
```

## 协议检查

可在运行时验证后端是否满足 explain 协议：

```python
from rhosocial.activerecord.backend.explain import (
    SyncExplainBackendProtocol,
    AsyncExplainBackendProtocol,
)

assert isinstance(backend, SyncExplainBackendProtocol)
assert isinstance(async_backend, AsyncExplainBackendProtocol)
```

## 在自定义后端中实现 `explain()`

1. **根据后端类型导入对应的混入类**（同步或异步）。
2. **将其加入类的 MRO**，放在存储后端基类之前。
3. **覆盖 `_parse_explain_result()`**，返回您的后端专属结果类。

```python
from pydantic import BaseModel
from typing import Any, Dict, List

from rhosocial.activerecord.backend.base import StorageBackend
from rhosocial.activerecord.backend.explain import SyncExplainBackendMixin
from rhosocial.activerecord.backend.explain.types import BaseExplainResult


class MyExplainRow(BaseModel):
    # 定义与您的数据库 EXPLAIN 输出匹配的字段
    detail: str


class MyExplainResult(BaseExplainResult):
    rows: List[MyExplainRow]


class MyBackend(SyncExplainBackendMixin, StorageBackend):
    def _parse_explain_result(
        self,
        raw_rows: List[Dict[str, Any]],
        sql: str,
        duration: float,
    ) -> MyExplainResult:
        rows = [MyExplainRow(**r) for r in raw_rows]
        return MyExplainResult(raw_rows=raw_rows, sql=sql, duration=duration, rows=rows)
```

如果您的数据库使用非标准 EXPLAIN 语法，还需要在 Dialect 中覆盖 `format_explain_statement()`。

## API 参考

### `backend.explain(expression, options=None)`

| 参数 | 类型 | 说明 |
|------|------|------|
| `expression` | `BaseExpression` | 除 `ExplainStatement` 以外的任意表达式 |
| `options` | `ExplainOptions \| None` | 可选的解释选项（类型、格式、analyze） |

**返回值**：后端专属的 `BaseExplainResult` 子类。

### `ExplainOptions`

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | `ExplainType \| None` | `None` | `ExplainType.QUERY_PLAN` 表示查询计划模式 |
| `format` | `ExplainFormat \| None` | `None` | 输出格式（后端相关） |
| `analyze` | `bool` | `False` | 实际执行查询并包含运行时统计（PostgreSQL） |

### `SQLiteExplainResult` 方法

| 方法 / 属性 | 返回类型 | 说明 |
|-------------|----------|------|
| `analyze_index_usage()` | `IndexUsage` | `IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN` |
| `is_full_scan` | `bool` | 未使用索引时为 `True` |
| `is_index_used` | `bool` | 使用了任意索引时为 `True` |
| `is_covering_index` | `bool` | 使用覆盖索引（无主表访问）时为 `True` |

### `SQLiteExplainQueryPlanResult` 方法

与上表相同的 `analyze_index_usage()`、`is_full_scan`、`is_index_used`、`is_covering_index`，基于 `EXPLAIN QUERY PLAN` 返回的 `detail` 文本进行分析。
