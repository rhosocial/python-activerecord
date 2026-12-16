# 测试配置

## 概述

本节介绍如何为 {backend} 后端配置测试环境。

通用测试策略（DummyBackend、SQLite 集成）见[核心后端测试指南](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/testing/backend_testing.md)。

## 使用 {database} 后端进行端到端测试

要完整测试 {database} 的行为，请用真实数据库配置 {database} 后端：

```python
import os
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend, {Backend}ConnectionConfig
from typing import ClassVar


class User(ActiveRecord):
    name: str
    email: str

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls) -> str:
        return 'users'


# Read configuration from environment variables
config = {Backend}ConnectionConfig(
    host=os.environ.get('DB_HOST', 'localhost'),
    port=int(os.environ.get('DB_PORT', {port})),
    database=os.environ.get('DB_DATABASE', 'test'),
    username=os.environ.get('DB_USER', 'root'),
    password=os.environ.get('DB_PASSWORD', ''),
)
User.configure(config, {Backend}Backend)
```

## 测试夹具

```python
import pytest


@pytest.fixture
def backend_config():
    return {Backend}ConnectionConfig(
        host='localhost',
        port={port},
        database='test',
        username='root',
        password='password',
    )


@pytest.fixture
def backend(backend_config):
    backend = {Backend}Backend(connection_config=backend_config)
    backend.connect()
    yield backend
    backend.disconnect()
```

## 另请参阅

- [核心后端测试指南](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/testing/backend_testing.md) —— 三层测试策略
