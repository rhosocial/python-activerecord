# 事务隔离级别

## 概述

{database} 支持多种事务隔离级别，用于控制事务完整性对其他事务的可见程度。

## 可用的隔离级别

| 隔离级别 | 脏读 | 不可重复读 | 幻读 |
|----------------|------------|---------------------|--------------|
| READ UNCOMMITTED | 可能 | 可能 | 可能 |
| READ COMMITTED | 已防止 | 可能 | 可能 |
| REPEATABLE READ | 已防止 | 已防止 | 可能 |
| SERIALIZABLE | 已防止 | 已防止 | 已防止 |

<!-- 记录后端特有的默认值与行为 -->

## 设置隔离级别

### 同步

```python
# Set isolation level for a transaction
with User.transaction(isolation_level='READ COMMITTED'):
    user = User.query().where(User.c.id == 1).one()
    user.name = 'updated'
    user.save()
```

### 异步

```python
# Set isolation level for a transaction (async)
async with User.transaction(isolation_level='READ COMMITTED'):
    user = await User.query().where(User.c.id == 1).one()
    user.name = 'updated'
    await user.save()
```

## 隔离级别详解

### READ COMMITTED

<!-- 记录后端特有的行为 -->

### REPEATABLE READ

<!-- 记录后端特有的行为、默认级别、MVCC 细节 -->

### SERIALIZABLE

<!-- 记录后端特有的行为、适用场景 -->

## 另请参阅

- [死锁处理](deadlock.md) —— 死锁检测与重试
