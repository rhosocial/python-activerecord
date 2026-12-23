# 并行 Worker：{database} 特有说明

本文档介绍并行 Worker 场景中 {database} 特有的细节。通用模式（多进程生命周期、异步行为、死锁预防原则、应用拆分）见[核心并行 Worker 模式](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/scenarios/parallel_workers.md)。

## {database} 并发特性

| 特性 | {database} |
| --- | --- |
| 锁粒度 | |
| 并发写入 | |
| 死锁检测 | |
| 异步驱动 | |
| threadsafety | |

## 死锁检测

{database} 具备自动死锁检测。发生死锁时，它会自动回滚其中一个事务。

### 死锁错误检测

```python
def _is_deadlock(exc: Exception) -> bool:
    """Check whether the exception is a {database} deadlock."""
    # TODO: Implement backend-specific detection
    msg = str(exc)
    return 'deadlock' in msg.lower()
```

### 死锁重试模式

```python
import time

def claim_posts_with_retry(batch_size: int = 5, max_retry: int = 3) -> list:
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
                time.sleep(0.05 * (attempt + 1))
                continue
            raise
    return []
```

## FastAPI 最佳实践

### 请求级 BackendGroup（MySQL）

对于 MySQL（threadsafety=1），使用请求级 BackendGroup：

```python
@asynccontextmanager
async def get_request_db():
    config = load_config()
    group = AsyncBackendGroup(
        name="request",
        models=[AsyncUser, AsyncPost],
        config=config,
        backend_class=AsyncMySQLBackend,
    )
    try:
        await group.configure()
        backend = group.get_backend()
        async with backend.context():
            yield backend
    finally:
        await group.disconnect()
```

### BackendPool（PostgreSQL）

对于 PostgreSQL（threadsafety=2），使用 BackendPool 做连接池：

```python
from rhosocial.activerecord.connection.pool import PoolConfig, AsyncBackendPool

async def init_pool():
    pool_config = PoolConfig(
        min_size=2,
        max_size=10,
        backend_factory=lambda: AsyncPostgresBackend(connection_config=config),
    )
    _pool = AsyncBackendPool(pool_config)
```

## 平台特有说明

### Windows

在 Windows 上，异步 Worker 可能需要 `WindowsSelectorEventLoopPolicy`：

```python
import asyncio
import sys

def worker_async(post_ids: list) -> int:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    return asyncio.run(async_worker_main(post_ids))
```

### macOS / Linux

无需特殊配置；默认事件循环即可正确工作。

## 另请参阅

- [核心并行 Worker 模式](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/scenarios/parallel_workers) —— 通用模式
- [事务支持](../transaction_support/deadlock.md) —— 死锁处理
