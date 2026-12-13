# Partition recipes

Engine-neutral recipes for the four common partitioning asks. Each one builds a
`PartitionRequest`, asks the dialect, and prints what it decided; none of them
assumes a backend, and none of them invents SQL. Run one against any dialect —
the answer, the refusal and the reason all come from the engine.

## 1. Monthly RANGE on a time column

```python
from datetime import date

from rhosocial.activerecord.backend.expression import Column, Parameter
from rhosocial.activerecord.backend.suggestion import (
    PartitionRequest,
    PartitionStrategy,
)
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
)

def monthly_definitions(dialect, months: int, first: date):
    """One RANGE boundary per month, upper bound exclusive."""
    definitions = []
    for step in range(1, months + 1):
        year, month = (first.year + (first.month - 1 + step) // 12,
                       (first.month - 1 + step) % 12 + 1)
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

A backends' `build` returns the inline `PARTITION BY` clause it can spell; a
backend with no inline partition syntax answers `False` with the reason, and the
caller can fall back to its own DDL path.

## 2. Tenant HASH

```python
request = PartitionRequest.for_build(
    PartitionStrategy.HASH,
    keys=(Column(dialect, "tenant_id"),),
    count=8,
)
```

For an unpartitioned-by-key flavour use `PartitionStrategy.KEY`. On a backend
where HASH needs explicit definitions rather than a count, the answer is `False`
and the report names what is missing.

## 3. Time then tenant (subpartition)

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

MySQL and MariaDB append `SUBPARTITION BY HASH (tenant_id) SUBPARTITIONS 4`;
Oracle appends its own `SUBPARTITION BY`; PostgreSQL expresses the same intent as
a nested `PARTITION BY` on each child partition. What each engine cannot spell is
refused with a reason rather than rendered as something else.

## 4. Retention by cutoff

```python
request = PartitionRequest.for_retention(
    PartitionStrategy.RANGE,
    table="events",
    cutoff=Parameter(dialect, date(2026, 1, 1)),
    definitions=monthly_definitions(dialect, 12, date(2025, 1, 1)),
)
answer = dialect.suggest_partition_retention(request)
```

PostgreSQL detaches and drops the dated partitions; MySQL/MariaDB and Oracle drop
by boundary. ClickHouse has no cutoff semantics and answers `None` when no
explicit partition ids were supplied; BigQuery points at the table-level
expiration option instead of a partition statement.

## Reading the answer

```python
from rhosocial.activerecord.migration.manager import TableMigrationManager

outcome = TableMigrationManager.partition_suggestion_outcome(dialect, request)
if outcome.is_actionable:
    apply(outcome.operations)
else:
    print(outcome.state, outcome.reason, outcome.alternatives)
```

`ACTIONS` carries the expression chain, `UNSUPPORTED` carries `reason` +
`alternatives`, `NO_ACTION` means nothing was needed, and the resolver's
`NO_PROTOCOL` means the dialect does not implement the verb at all.