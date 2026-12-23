# 安装指南

## 系统要求

- Python 3.8+
- {database} x.x+
- pip 或 poetry

## 安装步骤

### 1. 创建虚拟环境

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# or
.venv\Scripts\activate  # Windows
```

### 2. 安装核心库与 {database} 后端

```bash
# Install core library
pip install rhosocial-activerecord

# Install {database} backend
pip install rhosocial-activerecord-{backend}
```

### 3. 安装 {database} 驱动

此后端需要 `{driver-package}`：

```bash
pip install {driver-package}
```

⚠️ **注意**：此后端不支持其他 {database} 驱动。请确保使用 `{driver-package}`。

## 异步驱动要求

如果你打算使用异步 API（`Async{Backend}Backend`），请先确认是否需要单独的异步驱动包：

| 后端 | 同步驱动 | 异步驱动 | 是否独立包？ |
|---------|-------------|--------------|-------------------|
| MySQL | `mysql-connector-python` | `mysql.connector.aio` | 否（同一个包） |
| PostgreSQL | `psycopg` | `psycopg` (AsyncConnection) | 否（同一个库） |
| MariaDB | `mariadb` | `mariadb` (asyncConnect) | 否（同一个库，v2.0.0+） |
| SQL Server | `pyodbc` | `aioodbc` | **是** |
| Oracle | `oracledb` | `oracledb` (thin mode) | 否（同一个库） |

SQL Server 的异步支持：

```bash
pip install aioodbc
```

**注意**：部分后端会延迟加载其异步组件。如果导入 `Async{Backend}Backend` 时未安装异步驱动，会在导入时得到 `ImportError`。

## 验证安装

### 同步

```python
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend

backend = {Backend}Backend(
    host='localhost',
    port={port},
    database='test_db',
    username='root',
    password='password'
)
backend.connect()
print(f"{database} version: {backend.get_server_version()}")
backend.disconnect()
```

### 异步

```python
import asyncio
from rhosocial.activerecord.backend.impl.{backend} import Async{Backend}Backend, {Backend}ConnectionConfig

async def main():
    config = {Backend}ConnectionConfig(
        host='localhost',
        port={port},
        database='test_db',
        username='root',
        password='password'
    )
    backend = Async{Backend}Backend(config)
    await backend.connect()
    print(f"{database} version: {backend.get_server_version()}")
    await backend.disconnect()

asyncio.run(main())
```

**注意**：`{Backend}ConnectionConfig` 由同步与异步后端共用——它们使用同一个配置对象。

💡 *AI Prompt:* "{driver-package} 有什么优势？"
