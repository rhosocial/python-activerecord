# Partition recipes

Engine-neutral recipes for the four common partitioning asks. Each one builds a
concrete `Partition<Operation>Request`, asks the dialect, and reads the typed
answer; none of them assumes a backend, and none of them invents SQL. Run one
against any dialect -- the answer, the refusal and the alternatives all come
from the engine.

## 1. Monthly RANGE on a time column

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

request = PartitionBuildRequest(
    strategy=PartitionStrategy.RANGE,
    keys=(Column(dialect, "created_at"),),
    definitions=monthly_definitions(dialect, 13, date(2026, 1, 1)),
)
answer = dialect.suggest_partition_build(request)
```

A backend's `build` returns the inline `PARTITION BY` clause it can spell; a
backend with no inline partition syntax refuses explicitly, naming the
alternatives it does offer, and the caller can fall back to its own DDL path.

## 2. Tenant HASH

```python
request = PartitionBuildRequest(
    strategy=PartitionStrategy.HASH,
    keys=(Column(dialect, "tenant_id"),),
    count=8,
)
```

For an unpartitioned-by-key flavour use `PartitionStrategy.KEY`. On a backend
where HASH needs explicit definitions rather than a count, the answer is a
refusal whose property reports name what is missing.

## 3. Time then tenant (subpartition)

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

MySQL and MariaDB append `SUBPARTITION BY HASH (tenant_id) SUBPARTITIONS 4`;
Oracle appends its own `SUBPARTITION BY`; PostgreSQL expresses the same intent as
a nested `PARTITION BY` on each child partition. What each engine cannot spell is
refused rather than rendered as something else.

## 4. Retention by cutoff

```python
request = PartitionRetentionRequest(
    strategy=PartitionStrategy.RANGE,
    table="events",
    cutoff=Parameter(dialect, date(2026, 1, 1)),
    definitions=monthly_definitions(dialect, 12, date(2025, 1, 1)),
)
answer = dialect.suggest_partition_retention(request)
```

Each engine keeps its own semantics for a cutoff: some detach and drop dated
partitions, others drop by boundary, and an engine without cutoff semantics can
refuse or report that no action is needed. The answer says which of those it is.

## Reading the answer

```python
from rhosocial.activerecord.backend.suggestion import SuggestionValueState

answer = dialect.suggest_partition_retention(request)
if answer.state is SuggestionValueState.VALUED:
    apply(answer.operations)
else:
    print(answer.status, answer.state, answer.alternatives, answer.property_reports)
```

`valued` carries the expression chain in `operations`; `refused` is always
`absent`, names `PartitionOperation` alternatives, and explains each refused
property in `property_reports`; `absorbed` means the work is carried elsewhere.
A dialect that does not implement the operation has no `suggest_partition_*`
method at all -- a structural skip, not a refusal.
