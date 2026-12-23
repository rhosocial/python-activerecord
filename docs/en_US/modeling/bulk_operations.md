# Model-Layer Bulk Operations

Beyond the backend's low-level batch DML/DQL interface, the library offers a higher-level
bulk API at the model (ActiveRecord) layer: `bulk_create`, `bulk_update` and `bulk_delete`.
These handle many records in a single SQL statement while keeping the model layer's
validation, events and automatic population (primary keys, timestamps) intact.

## Prerequisites

To use bulk operations, a model mixes in `BulkOperationsMixin` (synchronous) or
`AsyncBulkOperationsMixin` (asynchronous):

```python
from typing import List
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.base.bulk_operations import BulkOperationsMixin

class User(BulkOperationsMixin, ActiveRecord):
    @classmethod
    def table_name(cls):
        return "users"

    id: int
    name: str
    email: str
```

## Bulk create (`bulk_create`)

Inserts many records at once, populating primary keys and firing events.

```python
users = [
    User(name="Alice", email="alice@example.com"),
    User(name="Bob", email="bob@example.com"),
    User(name="Charlie", email="charlie@example.com"),
]

created = User.bulk_create(users, batch_size=50)
print(f"Created {len(created)} records")
for user in created:
    print(f"  ID: {user.id}, Name: {user.name}")
```

> **Note**: `batch_size` controls how many records go into each batch. The default is used
> when it is not given.

## Bulk update (`bulk_update`)

Updates the named fields in one statement, using a `CASE WHEN` shape.

```python
# change some user data
users = User.find_all().all()[:5]
for i, user in enumerate(users):
    user.name = f"Updated_{i}"

# update the name field in bulk
updated = User.bulk_update(users, fields=["name"])
print(f"Updated {len(updated)} records")
```

> **Important**: `fields` is required — it names exactly which fields to write. The method
> does not detect dirty fields for you.

## Bulk delete (`bulk_delete`)

Deletes many records, and honours soft deletion (a soft-deleting model goes through
`prepare_delete`).

```python
# delete every admin test user
admin_users = User.query().where(User.c.role == "admin").all()
deleted_count = User.bulk_delete(admin_users)
print(f"Deleted {deleted_count} admin records")
```

## Transaction behaviour

Every bulk operation runs inside a transaction by default. If a batch fails, the whole
operation rolls back (the `WHOLE` commit mode).

```python
from rhosocial.activerecord.backend.result import BatchCommitMode

# commit each batch independently
User.bulk_create(users, batch_size=20, commit_mode=BatchCommitMode.PER_BATCH)
```

## Async support

The async signatures match the sync ones exactly; they only need `await`:

```python
from rhosocial.activerecord.base.bulk_operations import AsyncBulkOperationsMixin

class AsyncUser(AsyncBulkOperationsMixin, ActiveRecord):
    @classmethod
    def table_name(cls):
        return "users"

    id: int
    name: str
    email: str

async def create_users_async():
    users = [
        AsyncUser(name="Alice", email="alice@example.com"),
        AsyncUser(name="Bob", email="bob@example.com"),
    ]
    created = await AsyncUser.bulk_create(users)
    return created
```

## Errors

| Exception | Meaning |
|-----------|---------|
| `BulkStateError` | The record's state is not legal (creating a record that already has an ID, or updating/deleting one that was never persisted) |
| `BulkValidationError` | The record failed model validation |

```python
from rhosocial.activerecord.base.bulk_operations import BulkStateError, BulkValidationError

try:
    User.bulk_create(invalid_users)
except BulkValidationError as e:
    print(f"Validation failed: {e}")
except BulkStateError as e:
    print(f"State error: {e}")
```

## How it differs from the backend's batch operations

The library offers **two layers** of batch interface, with different emphases:

| Layer | API | Emphasis |
|-------|-----|----------|
| **Model** | `bulk_create` / `bulk_update` / `bulk_delete` | Validation, events and field mapping; works on ActiveRecord instances |
| **Backend** | `execute_batch_dml` / `execute_batch_dql` | Operates on SQL expressions directly; more flexibility and throughput, aimed at expression construction |

> The backend layer is described in [Performance — Batch Operations](../performance/batch_operations.md).
