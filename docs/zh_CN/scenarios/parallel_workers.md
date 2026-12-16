# 并行 Worker 模式

当应用需要处理海量数据时——批量导入、周期性的分析、任务队列消费者——并行运行多个 Worker 是自然的做法。但 rhosocial-activerecord 的连接模型带来一个大多数开发者遇到过晚的约束：单个 ActiveRecord 类持有一条连接，而这条连接不能安全地在线程或协程之间共享。

本文档解释该约束为何存在、正确的模式是什么，以及如何处理各后端之间不同的数据库特有细节。

## 为什么每个类一条连接

每次调用 `MyModel.configure(config, Backend)` 都会把后端实例写到类属性（`MyModel.__backend__`）上。这是刻意的设计选择——它让 API 保持简单，避免隐藏状态。但这也意味着 `MyModel` 的所有实例共享同一条底层数据库连接。

在多线程环境中，两个线程同时调用 `MyModel.find()` 会在同一条连接上交错执行。大多数数据库驱动不支持这样做：游标会被破坏，查询会以晦涩的错误失败，连接会泄漏。`mysql-connector-python` 的文档明确说明了这一点，`psycopg` 也是如此。

事务让这一点从"可能"变成"确定"：事务属于打开它的线程，只有该线程可以嵌套它（嵌套会变成保存点）。第二个线程在同一条连接上开启事务会被拒绝，并抛出说明原因的 `TransactionError`，而不是允许 `BEGIN`/`COMMIT` 交错执行、直到记账在遥远的地方报告 "No active transaction to commit"。最外层事务结束时所有权释放，之后连接可被其他线程使用。

异步代码存在同样的问题，只是更隐蔽。事件循环是单线程的，所以两个协程无法真正并发——但它们可以在每个 `await` 点交错。如果一个协程正在查询中途，另一个协程开始执行，连接状态就会被破坏。这里通过身份而不是线程来区分任务。

两种情况的解决方法相同：**不要共享连接**。每个独立的工作单元都需要自己的后端实例。

## 多进程：正确的方式

多进程让每个 Worker 拥有自己的内存空间、自己的 Python 解释器和自己的数据库连接。`configure()` 调用发生在进程启动之后，因此每个子进程建立独立的连接——不共享，不冲突。

模式很直接：

```python
import multiprocessing
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig
from models import Post

def worker(post_ids: list[int]):
    # Configure inside the child process — each process gets its own connection
    config = MySQLConnectionConfig(
        host="localhost", port=3306,
        database="mydb", username="app", password="secret",
    )
    User.configure(config, MySQLBackend)
    Post.__backend__ = User.backend()

    try:
        for post_id in post_ids:
            post = Post.find_one(post_id)
            if post is None:
                continue
            post.view_count += 1
            post.save()
    finally:
        User.backend().disconnect()

if __name__ == "__main__":
    post_ids = list(range(1, 101))
    chunk_size = 25
    with multiprocessing.Pool(processes=4) as pool:
        chunks = [post_ids[i:i+chunk_size] for i in range(0, len(post_ids), chunk_size)]
        pool.map(worker, chunks)
```

关键细节是 `configure()` 要在子进程内运行，而不是在 `fork` 之前。如果在父进程中配置后端再 fork，子进程会继承父进程的文件描述符——对于 TCP 连接，这意味着两个进程试图读同一个 socket，破坏协议流。

## 异步行为：进程内串行

在单个进程内，使用单连接后端的异步代码是串行执行的。你不能用 `asyncio.gather()` 在同一条连接上并发运行多个事务：第一个开始的任务拥有连接的当前事务，第二个会被拒绝并抛出 `TransactionError`，而不是悄悄弄乱隔离级别计数器。

```python
# This raises TransactionError for every task after the first
async def wrong(post_ids: list[int]):
    await asyncio.gather(*[update_one(pid) for pid in post_ids])

# This works — sequential execution
async def correct(post_ids: list[int]):
    for pid in post_ids:
        await update_one(pid)

# And this gives each task its own connection
async def parallel(post_ids: list[int]):
    async with pool.transaction() as tx:
        ...
```

连接池才是获得并发的方式：`AsyncBackendPool.connection()` 和 `AsyncBackendPool.transaction()` 为每个任务分配自己的连接，所有权检查因此不会触发。`pool.transaction()` 走的是同一个 `begin()` 闸口，而不是绕过它。

异步的优势不在进程内的并发，而在 I/O 边界的效率。协程发出查询并等待响应时，事件循环可以处理其他工作——读队列、处理 HTTP 请求、写日志。数据库查询本身仍然一次执行一个。

真正的并发来自运行多个进程，每个进程有自己的连接和事件循环。

## 死锁预防

多个进程写同一张表时，如果加锁顺序不一致就可能死锁。以下通用原则与具体数据库无关：

**一致的加锁顺序。** 如果两个事务需要锁定行 A 和 B，始终按相同顺序锁定（如按主键升序）。这消除了导致死锁的循环等待条件。

**短事务。** 事务尽量简短。事务内每个 `await` 都是其他进程获取锁并造成死锁的机会。

**原子领取。** 不要分两步先读行再更新，而是合并到单个事务中。这缩短了持有锁的时间窗口。

**数据分区。** 如果能为每个 Worker 分配互不相交的数据（按 ID 范围、哈希或状态），就完全没有锁竞争。

**死锁重试。** 所有主流数据库都会自动检测死锁并回滚其中一个事务。捕获错误并重试，通常比通过锁顺序来预防死锁更简单。

具体的错误码与检测机制因数据库而异——详见各后端的 `scenarios/parallel_workers.md`。

## 何时拆分应用

在生产系统中，Web 请求处理与批处理的资源画像通常差别很大。Web 请求短小、对延迟敏感，适合连接池。批处理任务长时间运行、以吞吐量为导向，适合不与请求流量竞争的专用连接。

实际建议是把它们部署为独立进程：Web 应用用自己的连接管理处理 HTTP 请求，独立的 Worker 池用自己的连接处理批处理任务。它们可以共享同一个数据库，但不共享连接。

## 另请参阅

- [Worker Pool 模块](../worker_pool/README.md) —— 带生命周期钩子的托管多进程任务执行
- [连接管理](../connection/README.md) —— 用于组织连接的 BackendGroup 与 BackendManager
- [MySQL 并行 Worker](../../../../python-activerecord-mysql/docs/en_US/scenarios/parallel_workers.md) —— MySQL 特有的死锁错误码、测试结果、FastAPI 模式
- [PostgreSQL 并行 Worker](../../../../python-activerecord-postgres/docs/en_US/scenarios/parallel_workers.md) —— PostgreSQL 特有的细节、BackendPool 用法
