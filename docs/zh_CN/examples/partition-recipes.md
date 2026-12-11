# 场景配方

四种常见分区需求的引擎中立配方。每个配方都构造 `PartitionRequest`、询问方言、
并打印结果；不假定任何后端，也不自行拼 SQL。拿任意方言跑一遍即可——答案、
拒绝与原因都来自引擎。

## 1. 按时间列做月度 RANGE

```python
from datetime import date

from rhosocial.activerecord.backend.expression import Column, Parameter
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.suggestion import (
    PartitionRequest,
    PartitionStrategy,
)

def monthly_definitions(dialect, months: int, first: date):
    """每月一个上界（不含）的 RANGE 分区定义。"""
    definitions = []
    for step in range(1, months + 1):
        year = first.year + (first.month - 1 + step) // 12
        month = (first.month - 1 + step) % 12 + 1
        boundary = Parameter(dialect, date(year, month, 1))
        definitions.append(
            PartitionDefinitionExpression(dialect, less_than=(boundary,), values_in=None)
        )
    return definitions

request = PartitionRequest.for_build(
    PartitionStrategy.RANGE,
    keys=(Column(dialect, "created_at"),),
    definitions=monthly_definitions(dialect, 13, date(2026, 1, 1)),
)
answer = dialect.suggest_partition_build(request)
```

能拼内联分区的后端返回其 `PARTITION BY` 子句；没有内联语法的后端返回 `False`
与原因，调用方可退回自己的 DDL 路径。

## 2. 租户 HASH

```python
request = PartitionRequest.for_build(
    PartitionStrategy.HASH,
    keys=(Column(dialect, "tenant_id"),),
    count=8,
)
```

想用“不指定键列”的形式就用 `PartitionStrategy.KEY`。若某后端的 HASH 需要显式
定义而非数量，答案就是 `False`，报告会指出缺什么。

## 3. 时间 + 租户（二次分区）

```python
from rhosocial.activerecord.backend.suggestion import PartitionSubpartition

request = PartitionRequest.for_build(
    PartitionStrategy.RANGE,
    keys=(Column(dialect, "created_at"),),
    definitions=monthly_definitions(dialect, 13, date(2026, 1, 1)),
    subpartition=PartitionSubpartition(
        strategy=PartitionStrategy.HASH,
        keys=(Column(dialect, "tenant_id"),),
        count=4,
    ),
)
```

MySQL/MariaDB 追加 `SUBPARTITION BY HASH (tenant_id) SUBPARTITIONS 4`；Oracle 追加
自己的 `SUBPARTITION BY`；PostgreSQL 把同一意图表达为每个子分区自身的嵌套
`PARTITION BY`。引擎拼不出来的东西会被显式拒绝并给出原因，而不是被渲染成别的样子。

## 4. 按截止日期退役分区

```python
request = PartitionRequest.for_retention(
    PartitionStrategy.RANGE,
    table="events",
    cutoff=Parameter(dialect, date(2026, 1, 1)),
    definitions=monthly_definitions(dialect, 12, date(2025, 1, 1)),
)
answer = dialect.suggest_partition_retention(request)
```

PostgreSQL 先 detach 再 drop 有日期的分区；MySQL/MariaDB 与 Oracle 按边界删除。
ClickHouse 没有 cutoff 语义，未给显式分区 id 时答 `None`；BigQuery 指向表级过期
选项而不是分区语句。

## 如何读答案

```python
from rhosocial.activerecord.migration.manager import TableMigrationManager

outcome = TableMigrationManager.partition_suggestion_outcome(dialect, request)
if outcome.is_actionable:
    apply(outcome.operations)
else:
    print(outcome.state, outcome.reason, outcome.alternatives)
```

`ACTIONS` 带表达式链，`UNSUPPORTED` 带 `reason` 与 `alternatives`，`NO_ACTION`
表示无需动作，解析层的 `NO_PROTOCOL` 表示该方言没有实现这个动词。