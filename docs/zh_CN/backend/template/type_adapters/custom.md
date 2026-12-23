# 自定义类型适配器

## 概述

当内置类型适配器无法满足需求时，你可以创建自定义适配器来处理特殊数据类型。这适用于存储复杂对象、领域特定类型，或任何需要自定义序列化的数据。

## 创建自定义适配器

### Pydantic 字段验证器

自定义类型转换最简单的方式是使用 Pydantic 的 `field_validator`：

```python
from pydantic import field_validator
from rhosocial.activerecord.model import ActiveRecord


class Address:
    def __init__(self, street: str, city: str, zip_code: str):
        self.street = street
        self.city = city
        self.zip_code = zip_code

    def to_json(self) -> str:
        import json
        return json.dumps({
            'street': self.street,
            'city': self.city,
            'zip_code': self.zip_code,
        })

    @classmethod
    def from_json(cls, data: str) -> 'Address':
        import json
        d = json.loads(data)
        return cls(d['street'], d['city'], d['zip_code'])


class User(ActiveRecord):
    address: str

    @field_validator('address', mode='before')
    @classmethod
    def serialize_address(cls, v):
        if isinstance(v, Address):
            return v.to_json()
        return v

    @field_validator('address', mode='after')
    @classmethod
    def deserialize_address(cls, v):
        if isinstance(v, str):
            return Address.from_json(v)
        return v
```

### SQLTypeAdapter（高级）

如需更精细地控制转换过程，可以继承 `SQLTypeAdapter`：

<!-- 如果后端提供 SQLTypeAdapter 模式，在此记录。示例：

```python
from rhosocial.activerecord.backend.type_adapter import SQLTypeAdapter


class AddressAdapter(SQLTypeAdapter):
    def to_database(self, value):
        """Convert Python object to database value."""
        if isinstance(value, Address):
            return value.to_json()
        return value

    def from_database(self, value):
        """Convert database value to Python object."""
        if isinstance(value, str):
            return Address.from_json(value)
        return value


# Register the adapter
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend
{Backend}Backend.register_adapter(Address, AddressAdapter())
```

-->

## 适配器优先级

当多个适配器都能处理同一类型时，最具体的适配器优先：

1. 已注册的自定义适配器（最高优先级）
2. 内置类型适配器
3. 默认转换（最低优先级）

## 另请参阅

- [类型映射](mapping.md) —— 内置类型映射
- [核心：自定义类型](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/custom_types)

💡 *AI Prompt:* "如何把 Python dataclass 存入 {database} 列？"
