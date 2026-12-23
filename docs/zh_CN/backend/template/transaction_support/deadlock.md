# 死锁处理

## 概述

死锁发生在两个或多个事务互相等待对方释放锁、形成循环依赖时。{database} 会自动检测死锁并回滚其中一个事务。

## {database} 的死锁行为

<!-- 记录后端特有的死锁检测。示例：

### MySQL

MySQL InnoDB 内置死锁检测算法。检测到死锁时，会自动回滚代价较小的事务。

- 错误码：errno 1213
- 检测：由 `innodb_deadlock_detect` 自动进行（默认启用）
- 回滚：回滚代价较小的事务

### PostgreSQL

PostgreSQL 同样具备自动死锁检测。

- 错误码：SQLSTATE 40P01
- 检测：自动
- 回滚：回滚其中一个事务

-->

## 检测死锁

<!-- 记录如何在 Python 中检测死锁。示例：

### MySQL

```python
def _is_deadlock(exc: Exception) -> bool:
    """Check whether the exception is a MySQL deadlock."""
    msg = str(exc)
    return "1213" in msg or "deadlock" in msg.lower()
```

### PostgreSQL

```python
def _is_deadlock(exc: Exception) -> bool:
    """Check if exception is a PostgreSQL deadlock."""
    if hasattr(exc, 'sqlstate'):
        return exc.sqlstate == '40P01'
    msg = str(exc)
    return '40P01' in msg or 'deadlock' in msg.lower()
```

-->

## 重试策略

推荐做法是捕获死锁错误并以指数退避重试：

### 同步

```python
import time

def _is_deadlock(exc: Exception) -> bool:
    """Check whether the exception is a {database} deadlock."""
    # TODO: Implement backend-specific detection
    msg = str(exc)
    return 'deadlock' in msg.lower()


def claim_posts_with_retry(batch_size: int = 5, max_retry: int = 3) -> list:
    """Atomic claim with automatic deadlock retry."""
    for attempt in range(max_retry):
        try:
            with Post.transaction():
                pending = (
                    Post.query()
                        .where(Post.c.status == "draft")
                        .order_by(Post.c.id)
                        .limit(batch_size)
                        .all()
                )
                if not pending:
                    return []
                for post in pending:
                    post.status = "processing"
                    post.save()
                return pending
        except Exception as e:
            if _is_deadlock(e) and attempt < max_retry - 1:
                time.sleep(0.05 * (attempt + 1))  # exponential back-off
                continue
            raise
    return []
```

### 异步

```python
import asyncio

async def claim_posts_with_retry(batch_size: int = 5, max_retry: int = 3) -> list:
    """Atomic claim with automatic deadlock retry (async version)."""
    for attempt in range(max_retry):
        try:
            async with Post.transaction():
                pending = (
                    await Post.query()
                        .where(Post.c.status == "draft")
                        .order_by(Post.c.id)
                        .limit(batch_size)
                        .all()
                )
                if not pending:
                    return []
                for post in pending:
                    post.status = "processing"
                    await post.save()
                return pending
        except Exception as e:
            if _is_deadlock(e) and attempt < max_retry - 1:
                await asyncio.sleep(0.05 * (attempt + 1))  # exponential back-off
                continue
            raise
    return []
```

## 最佳实践

| 原则 | 说明 |
|-----------|-------------|
| **数据分区** | 按 ID 范围或哈希把数据分配给各 Worker，使它们永不触碰相同的行 |
| **一致的加锁顺序** | 锁定多个资源时，始终按固定顺序请求 |
| **短事务** | 事务中只保留必要的操作 |
| **原子领取** | 在同一个事务内查询并更新任务状态 |
| **死锁重试** | 捕获死锁错误并以退避方式重试 |

## 另请参阅

- [核心：并行 Worker 模式](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/scenarios/parallel_workers) —— 死锁预防原则
