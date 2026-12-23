# 分区配方

四种常见分区需求的引擎中立配方。每个配方构造一个具体的
`Partition<Operation>Request`，询问方言，并读取类型化答案；它们不假设任何
后端，也不自己拼 SQL。对任意方言运行即可 —— 答案、拒绝与替代方案都来自引擎。

## 1. 时间列上的按月 RANGE

```python
from datetime import date

from rhosocial.activerecord.backend.expression import Column, Parameter
from rhosocial.activerecord.backend.suggestion import (
    PartitionBuildRequest,
    PartitionStrategy,
)
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
)

def monthly_definitions(dialect, months: int, first: date):
    """每月一个 RANGE 边界，上界不含。"""
    definitions = []
    for step in range(1, months + 1):
        year, month = (first.year + (first.month - 1 + step) // 12,
                       (first.month - 1 + step) % 12 + 1)
        boundary = Parameter(dialect, date(year, month, 1))
        definitions.append(
            PartitionDefinitionExpression(dialect, less_than=(boundary,), values_in=None)
        )
    return definitions

request = PartitionBuildRequest(
    strategy=PartitionStrategy.RANGE,
    keys=(Column(dialect, "created_at"),),
    definitions=monthly_definitions(dialect, 13, date(2026, 1, 1)),
)
answer = dialect.suggest_partition_build(request)
```

后端的 `build` 返回它能拼出的内联 `PARTITION BY` 子句；没有内联分区语法的后端会
显式拒绝，并给出它确实提供的替代方案，调用方可回退到自己的 DDL 路径。

## 2. 租户 HASH

```python
request = PartitionBuildRequest(
    strategy=PartitionStrategy.HASH,
    keys=(Column(dialect, "tenant_id"),),
    count=8,
)
```

按键但不做哈希的形态用 `PartitionStrategy.KEY`。如果某个后端的 HASH 需要显式
定义而不是数量，答案会是一个拒绝，其属性报告会指出缺少什么。

## 3. 先时间后租户（子分区）

```python
from rhosocial.activerecord.backend.suggestion import PartitionSubpartition

request = PartitionBuildRequest(
    strategy=PartitionStrategy.RANGE,
    keys=(Column(dialect, "created_at"),),
    definitions=monthly_definitions(dialect, 13, date(2026, 1, 1)),
    subpartition=PartitionSubpartition(
        strategy=PartitionStrategy.HASH,
        keys=(Column(dialect, "tenant_id"),),
        count=4,
    ),
)
```

MySQL 与 MariaDB 追加 `SUBPARTITION BY HASH (tenant_id) SUBPARTITIONS 4`；
Oracle 追加自己的 `SUBPARTITION BY`；PostgreSQL 把同一意图表达为每个子分区上的
嵌套 `PARTITION BY`。引擎拼不出的部分会被拒绝，而不是渲染成别的东西。

## 4. 按 cutoff 保留

```python
request = PartitionRetentionRequest(
    strategy=PartitionStrategy.RANGE,
    table="events",
    cutoff=Parameter(dialect, date(2026, 1, 1)),
    definitions=monthly_definitions(dialect, 12, date(2025, 1, 1)),
)
answer = dialect.suggest_partition_retention(request)
```

每个引擎对 cutoff 有自己的语义：有的先 detach 再删除过期分区，有的按边界删除，
没有 cutoff 语义的引擎可以拒绝，也可以报告无需动作。答案会说明是哪一种。

## 读取答案

```python
from rhosocial.activerecord.backend.suggestion import SuggestionValueState

answer = dialect.suggest_partition_retention(request)
if answer.state is SuggestionValueState.VALUED:
    apply(answer.operations)
else:
    print(answer.status, answer.state, answer.alternatives, answer.property_reports)
```

`valued` 在 `operations` 中携带表达式链；`refused` 一定是 `absent`，给出
`PartitionOperation` 替代项，并在 `property_reports` 中解释每个被拒绝的属性；
`absorbed` 表示工作由别处承担。方言若未实现该操作，就根本没有对应的
`suggest_partition_*` 方法 —— 这是结构性跳过，不是拒绝。
