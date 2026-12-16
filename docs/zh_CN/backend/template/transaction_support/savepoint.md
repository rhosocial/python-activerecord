# 保存点

## 概述

保存点允许你在事务内创建检查点，并回滚到特定位置而不必中止整个事务。这适用于事务中部分操作可能失败的条件性操作。

## 使用保存点

```python
with User.transaction() as tm:
    user = User(username='alice')
    user.save()

    # Create a savepoint
    sp = tm.savepoint()

    try:
        # This might fail
        post = Post(title='Hello', author_id=user.id)
        post.save()
    except Exception:
        # Roll back to savepoint, keep the user
        tm.rollback_savepoint(sp)
```

## 异步保存点

```python
async with AsyncUser.transaction() as tm:
    user = AsyncUser(username='alice')
    await user.save()

    sp = await tm.savepoint()

    try:
        post = AsyncPost(title='Hello', author_id=user.id)
        await post.save()
    except Exception:
        await tm.rollback_savepoint(sp)
```

## 使用场景

### 条件性操作

```python
with Order.transaction() as tm:
    order = Order(user_id=user.id, total=100)
    order.save()

    sp = tm.savepoint()
    try:
        # Try to apply discount
        discount = Discount.find_one(coupon_code)
        order.total -= discount.amount
        order.save()
    except Exception:
        # Discount failed, continue without it
        tm.rollback_savepoint(sp)
```

### 错误恢复

```python
with User.transaction() as tm:
    sp = tm.savepoint()

    try:
        # Risky operation
        process_import(data)
    except ImportError:
        tm.rollback_savepoint(sp)
        # Continue with other work
```

## 另请参阅

- [隔离级别](isolation_level.md) —— 事务隔离
- [死锁处理](deadlock.md) —— 死锁检测
