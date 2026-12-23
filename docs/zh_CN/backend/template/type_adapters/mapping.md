# 类型映射

## 概述

本文档展示 {database} 数据类型如何映射到 Python 类型。映射由类型适配器系统自动处理——通常无需手动配置。

## 标准映射

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| INTEGER | int | |
| BIGINT | int | |
| SMALLINT | int | |
| DECIMAL | Decimal | |
| FLOAT | float | |
| DOUBLE | float | |
| VARCHAR | str | |
| TEXT | str | |
| DATE | date | |
| TIME | time | |
| DATETIME | datetime | |
| TIMESTAMP | datetime | |
| BOOLEAN | bool | |
| BLOB | bytes | |
| JSON | dict | |

<!-- 记录后端特有的类型映射。示例：

## {database} 特有映射

### ENUM

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| ENUM | str | 会针对允许值进行校验 |

### SET

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| SET | set | |

### JSON (MySQL)

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| JSON | dict | 原生 JSON 存储 |

### ARRAY (PostgreSQL)

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| INTEGER[] | list[int] | |
| TEXT[] | list[str] | |
| UUID[] | list[UUID] | |

### JSONB (PostgreSQL)

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| JSONB | dict | 支持索引的二进制 JSON |

### UUID (PostgreSQL)

| {database} 类型 | Python 类型 | 备注 |
|----------------|-------------|-------|
| UUID | UUID | 原生 UUID 类型 |

-->

## 用法示例

```python
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.base import FieldProxy
from typing import ClassVar


class User(ActiveRecord):
    name: str            # maps to VARCHAR
    age: int             # maps to INTEGER
    balance: float       # maps to FLOAT
    is_active: bool      # maps to BOOLEAN

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls) -> str:
        return 'users'
```

💡 *AI Prompt:* "存储 UUID 应该用哪种 {database} 类型？"
