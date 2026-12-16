# 连接管理

## 概述

`{Backend}Backend`（同步）与 `Async{Backend}Backend`（异步）都为每个后端实例维护**一条持久连接**。从 `ConnectionPoolMixin` 继承的 `pool_*` 配置字段会被配置类识别，但后端未必消费它们——请查阅下文的后端特有细节。

## 当前行为

### 同步后端

`{Backend}Backend.connect()` 打开一条到 {database} 服务器的持久连接。连接保持打开，直到调用 `disconnect()`。

```python
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend, {Backend}ConnectionConfig

config = {Backend}ConnectionConfig(
    host="localhost",
    port={port},
    database="myapp",
    username="app",
    password="secret",
)
backend = {Backend}Backend(config)
backend.connect()     # opens one persistent connection
```

### 异步后端

`Async{Backend}Backend.connect()` 打开一条持久的异步连接。API 与同步版本完全一致，只是带 `await` 前缀。

```python
import asyncio
from rhosocial.activerecord.backend.impl.{backend} import Async{Backend}Backend, {Backend}ConnectionConfig

config = {Backend}ConnectionConfig(
    host="localhost",
    port={port},
    database="myapp",
    username="app",
    password="secret",
)

async def main():
    backend = Async{Backend}Backend(config)
    await backend.connect()
    # ... use the backend ...
    await backend.disconnect()

asyncio.run(main())
```

## 连接生命周期准则

### 每个进程一个后端

在应用启动时一次性配置模型（不要放在请求处理函数里）。每次调用 `Model.configure(config, backend_class)` 都会创建新的后端实例和新的底层连接。

```python
# application startup (e.g., FastAPI lifespan)
from contextlib import asynccontextmanager
from fastapi import FastAPI
from rhosocial.activerecord.backend.impl.{backend} import Async{Backend}Backend, {Backend}ConnectionConfig
from myapp.models import User, Order

_config = {Backend}ConnectionConfig(
    host="db.prod.internal",
    port={port},
    database="myapp",
    username="app",
    password="secret",
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    User.configure(_config, Async{Backend}Backend)
    Order.configure(_config, Async{Backend}Backend)
    await User.backend().connect()
    await Order.backend().connect()
    yield
    await User.backend().disconnect()
    await Order.backend().disconnect()

app = FastAPI(lifespan=lifespan)
```

### 不要在请求处理函数内配置

```python
# ❌ Anti-pattern — creates a new connection on every request
@app.get("/users/{user_id}")
async def get_user(user_id: int):
    User.configure(_config, Async{Backend}Backend)
    await User.backend().connect()
    user = await User.find_one(user_id)
    await User.backend().disconnect()
    return user

# ✅ Correct — connection already open from lifespan
@app.get("/users/{user_id}")
async def get_user(user_id: int):
    return await User.find(user_id)
```

## 连接超时配置

| 参数 | 类型 | 默认值 | 说明 |
|-----------|------|---------|-------------|
| `connect_timeout` | `int` | `10` | 放弃连接尝试前的秒数 |
| `read_timeout` | `int` | `30` | 读操作超时前的秒数 |
| `write_timeout` | `int` | `30` | 写操作超时前的秒数 |

## 另请参阅

- [连接配置](configuration.md) —— 完整的配置选项列表
- [故障排除：连接问题](../troubleshooting/connection.md) —— 诊断连接错误
- [核心：连接管理](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/connection)
