# 与核心库的关系

## 架构概述

rhosocial-activerecord 采用模块化设计：核心库（`rhosocial-activerecord`）提供与数据库无关的 ActiveRecord 实现，数据库后端则是独立的扩展包。

{backend} 后端的命名空间位于 `rhosocial.activerecord.backend.impl.{backend}`，与其他后端（如 `sqlite`、`dummy`）同级。这意味着：

- 后端不参与 ActiveRecord 层的变更
- 后端严格遵循后端接口协议
- 后端的更新与核心库的 ActiveRecord 功能解耦

```
rhosocial.activerecord
├── backend.impl.sqlite      # SQLite backend
├── backend.impl.dummy       # Dummy backend for testing
└── backend.impl.{backend}   # {Backend} backend (this package)
    ├── {Backend}Backend
    ├── Async{Backend}Backend
    └── ...
```

## 后端职责

{backend} 后端负责以下事项：

### 1. SQL 方言生成

把通用查询构造器转换为 {database} 特有的 SQL 语句：

```python
# Core library: generic query building
query = User.query().where(User.c.age >= 18).order_by(User.c.created_at)

# {backend} backend: converted to {database} SQL
# SELECT * FROM users WHERE age >= 18 ORDER BY created_at
```

### 2. 数据类型映射

处理 {database} 特有的数据类型。完整映射表见[类型适配器](../type_adapters/mapping.md)。

### 3. 连接管理

提供 {database} 连接的建立、断开等底层操作。生命周期细节见[连接管理](../installation_and_configuration/pool.md)。

### 4. 事务控制

实现 {database} 事务的 BEGIN、COMMIT、ROLLBACK 逻辑。隔离级别与死锁处理见[事务支持](../transaction_support/README.md)。

## 快速开始

### 1. 安装

```bash
pip install rhosocial-activerecord
pip install rhosocial-activerecord-{backend}
```

### 2. 定义模型

```python
import uuid
from typing import ClassVar
from pydantic import Field
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.field import UUIDMixin, DefaultTimestampMixin


class User(UUIDMixin, DefaultTimestampMixin, ActiveRecord):
    username: str = Field(..., max_length=50)
    email: str

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls) -> str:
        return 'users'
```

### 3. 配置后端

```python
from rhosocial.activerecord.backend.impl.{backend} import (
    {Backend}Backend,
    {Backend}ConnectionConfig,
)

config = {Backend}ConnectionConfig(
    host='localhost',
    port={port},
    database='myapp',
    username='user',
    password='password',
)

User.configure(config, {Backend}Backend)
```

### 4. CRUD 操作

```python
# Create
user = User(username='tom', email='tom@example.com')
user.save()

# Read
user = User.query().where(User.c.username == 'tom').one()

# Update
user.email = 'tom.new@example.com'
user.save()

# Delete
user.delete()
```

💡 *AI Prompt:* "什么是 ActiveRecord 模式？它有哪些优缺点？"
