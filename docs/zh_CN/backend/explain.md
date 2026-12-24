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
| `OpenRead` | 在 B 树（表或索引）上打开一个只读游标 |
| `OpenWrite` | 在 B 树（表或索引）上打开一个可写游标；UPDATE 仍通过它读取行 |
| `Rewind` / `Last` | 将游标移到第一行 / 最后一行（全表扫描的开始） |
| `Next` / `Prev` | 将游标推进一行 |
| `SeekRowid` | 按 rowid 在**表**游标上定位（等值） |
| `SeekGE` / `SeekGT` / `SeekLE` / `SeekLT` / `SeekEQ` | 按键在游标上定位（索引 seek，或表游标上的 rowid 范围） |
| `Count` | 直接读取 B 树的条目数（表或覆盖索引上的 `COUNT(*)`） |
| `DeferredSeek` | 延迟移动主表游标，直到实际需要某列时才访问 |
| `IdxRowid` | 从当前索引游标读取 rowid |
| `Column` | 从游标读取列值 |
| `OpenAutoindex` | 构建规划器临时索引；不是持久索引游标 |

**P4 操作数说明游标位于哪棵 B 树**，P5 只是标志位：

| 游标 | P4 | 示例 |
|------|----|------|
| 表（rowid B 树） | 表的字段数，或为空（旧版输出） | `'4'`、`NULL` |
| 索引 B 树 | 索引的 `KeyInfo` 记录，以 `k(` 开头 | `'k(2,,)'` |

P5 不能代替 P4：`DISTINCT` 索引扫描以 `P5=0` 打开索引，而 `UPDATE` 以 `P5=8`
打开表用于写入。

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
| `IndexUsage.UNKNOWN`（`"unknown"`） | 证据不足：空计划、rowid / 主键访问（不是二级索引），或分类器无法读取的计划元素 |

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

#### 字节码判定的推导过程

分类器把程序读作**一组游标**，而不是数 `OpenRead` 的条数。它问三件事：每个游标位于哪棵
B 树（`OpenRead`/`OpenWrite` + P4）、程序是否导航过它（按 P1 命名的 seek 或
`Rewind`/`Next`）、以及是否有表被完整读取。

判定规则（按优先级）：

1. **没有任何游标行** — `UNKNOWN`。空程序、或只写行的计划（普通 `INSERT`）都不带证据；
   没有扫描不等于发生了扫描。
2. **存在被完整扫描的表** — `FULL_SCAN`。表游标被逐步推进且未被 seek，或 `Count` 直接读取
   其条目数。它高于别处的索引访问：这个判定回答的是"整个计划是否避开了全表扫描"。
3. **存在无法识别的游标**（P4 既不是 `k(...)` 也不是字段数）— `UNKNOWN`。
4. **有索引访问、没有表游标** — `COVERING_INDEX`。对索引的完整扫描（索引上的
   `DISTINCT` / `ORDER BY`）也属于此类：根本没有打开表游标。
5. **有索引访问、存在表游标** — `INDEX_WITH_LOOKUP`。
6. **其余情况** — `UNKNOWN`：rowid 访问，或只写的计划。

由 `OpenWrite` 打开的索引游标只有在程序 seek 或逐步推进它时才算索引**访问**。仅为记录被改
动的行而打开的索引（`IdxInsert`）是写入而非读取，因此带索引的表上执行
`UPDATE t SET c = 1` 仍是全表扫描，不会误报索引回表。

**rowid 访问不是二级索引。** `SeekRowid`（等值）与 `SeekGE`/`SeekGT`（范围）定位的是
**表**游标所在的 rowid B 树。那棵 B 树就是表本身，所以判定为 `UNKNOWN` —— 绝不给
`COVERING_INDEX`，也绝不给 `INDEX_WITH_LOOKUP`：

```
OpenRead   p1=0  p2=<table root>  p4='4'   # 表游标
SeekRowid  p1=0  ...                        # rowid 等值：不是索引
```

**典型形态：**

```
# 全表扫描：表游标被逐步推进，没有 seek
OpenRead  p1=0  p2=<table root>  p4='4'
Rewind    p1=0
Next      p1=0

# 索引回表：索引游标被 seek，且打开了表游标
OpenRead  p1=0  p2=<table root>  p4='4'
OpenRead  p1=1  p2=<index root>  p4='k(2,,)'
SeekGE    p1=1  ...
Next      p1=1
DeferredSeek p1=1
Column    p1=0  ...             # 正是这次主表读取构成了"回表"

# 覆盖索引：只打开索引游标（这里是一次 DISTINCT 索引扫描）
OpenRead  p1=2  p2=<index root>  p4='k(2,,)'  p5=0
Rewind    p1=2
Next      p1=2
```

**局限。** 游标编号在整个程序内匹配。`OpenAutoindex` 是规划器的临时索引，不属于本分类器
读取的游标打开行，因此自动索引计划只按持久游标判定。`WITHOUT ROWID` 表的主键 B 树**就是**
一棵索引 B 树，字节码无法把它与二级索引区分；查询计划文本可以（见下）。

#### 查询计划判定的推导过程

每条 `SCAN`/`SEARCH` 行按关系（relation）解析：

| detail 行 | 访问类型 |
|---|---|
| `SEARCH <rel> USING COVERING INDEX <idx>` / `SCAN <rel> USING COVERING INDEX <idx>` | 覆盖 |
| `SEARCH <rel> USING INDEX <idx>` / `SCAN <rel> USING INDEX <idx>` | 回表（一次搜索，或索引全扫加主表读取） |
| `SCAN <rel>`（无 `USING` 子句） | 全表扫描 |
| `SEARCH <rel> USING INTEGER PRIMARY KEY (...)` | **不是二级索引**（rowid） |
| `SEARCH <rel> USING PRIMARY KEY (...)` | **不是二级索引**（`WITHOUT ROWID` 主键 B 树即表本身） |
| `USING AUTOMATIC COVERING INDEX` / `USING AUTOMATIC INDEX` | 对**临时**规划器索引的覆盖 / 回表 |
| `VIRTUAL TABLE INDEX ...`、`(UNINDEXED)` | 未分类（不是 B 树索引访问） |

其余所有行都是结构性行，不参与判定：`MULTI-INDEX OR` 及其 `INDEX 1`/`INDEX 2` 子行（真正的
访问在它们下面的 `SEARCH` 行）、`SCALAR SUBQUERY`、`LIST SUBQUERY`、
`CORRELATED SCALAR SUBQUERY`、`COMPOUND QUERY`、`LEFT-MOST SUBQUERY`、`MATERIALIZE`、
`CO-ROUTINE`、`BLOOM FILTER ON ...`，以及 `USE TEMP B-TREE FOR ORDER BY` / `FOR GROUP BY` /
`FOR DISTINCT` —— 临时排序 B 树不是索引访问。

判定优先级（先按关系，再跨关系）：

1. 任一关系被完整扫描 → `FULL_SCAN`；
2. 否则任一关系以回表方式读取 → `INDEX_WITH_LOOKUP`；
3. 否则所有关系都是覆盖 → `COVERING_INDEX`；
4. 否则 → `UNKNOWN`。

单独一条覆盖行不再决定连接或子查询计划——外层的 `SCAN` 才是。同一关系上无法归类的访问
不会压过高已归类的访问，因此 `MULTI-INDEX OR` 中一支走二级索引、一支走 rowid 时，整体仍是
`INDEX_WITH_LOOKUP`。

**自动索引**按设计标为临时：`AUTOMATIC COVERING INDEX` 表示规划器为**本次执行**构建了一个
索引。判定描述的是这条访问路径，而不是 schema —— 调用方并没有一个可复用、可增加、可删除的
索引。

### SQLite 没有 `EXPLAIN ANALYZE`

SQLite 只有两种解释形式：`EXPLAIN`（字节码）与 `EXPLAIN QUERY PLAN`（策略文本）。二者都不
执行语句，因此没有可返回的实测计划。能力探测如实回答，`analyze` 请求会抛出
`UnsupportedFeatureError`，而不是被静默丢弃：

```python
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

assert backend.dialect.supports_explain_analyze() is False

try:
    backend.explain(query, ExplainOptions(analyze=True))
except UnsupportedFeatureError as error:
    print(error)  # 'sqlite' dialect does not support EXPLAIN ANALYZE. Suggestion: ...
```

需要策略文本时请求 `ExplainType.QUERY_PLAN`；去掉 `analyze`，保留 `format`（SQLite 只有一种
文本形式，会忽略格式请求）。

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
| `analyze` | `bool` | `False` | 实际执行查询并包含运行时统计（PostgreSQL）；SQLite 会以 `UnsupportedFeatureError` 拒绝 |

### 能力探测

| 探测方法 | SQLite 答案 | 含义 |
|----------|-------------|------|
| `supports_explain_plan()` | `True` | `EXPLAIN` / `EXPLAIN QUERY PLAN` 都返回行 |
| `supports_explain_analyze()` | `False` | SQLite 没有执行并测量计划的语句 |

### `SQLiteExplainResult` 方法

| 方法 / 属性 | 返回类型 | 说明 |
|-------------|----------|------|
| `analyze_index_usage()` | `IndexUsage` | `IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN` |
| `is_full_scan` | `bool` | 未使用索引时为 `True` |
| `is_index_used` | `bool` | 使用了任意索引时为 `True` |
| `is_covering_index` | `bool` | 使用覆盖索引（无主表访问）时为 `True` |

### `SQLiteExplainQueryPlanResult` 方法

与上表相同的 `analyze_index_usage()`、`is_full_scan`、`is_index_used`、`is_covering_index`，基于 `EXPLAIN QUERY PLAN` 返回的 `detail` 文本进行分析。
