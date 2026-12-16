# 时区处理

## 概述

{database} 对时间戳与时区的处理方式与 Python 不同。本文档说明 rhosocial-activerecord 如何弥合这一差异。

## 时间戳类型

<!-- 记录后端特有的时间戳类型。示例：

### MySQL：DATETIME 与 TIMESTAMP

| 类型 | 范围 | 时区 | 存储 |
|------|-------|----------|---------|
| DATETIME | 1000-01-01 至 9999-12-31 | 原样存储 | 8 字节 |
| TIMESTAMP | 1970-01-01 至 2038-01-19 | 转换为 UTC | 4 字节 |

### PostgreSQL：TIMESTAMP 与 TIMESTAMPTZ

| 类型 | 时区 | 存储 |
|------|----------|---------|
| TIMESTAMP | 原样存储 | 8 字节 |
| TIMESTAMPTZ | 转换为 UTC | 8 字节 |

-->

## Python 中的处理

```python
from datetime import datetime, timezone

# Store UTC
now = datetime.now(timezone.utc)

# {database} stores in its timezone
# The adapter handles conversion automatically
```

## 最佳实践

1. **存储 UTC**：时间戳始终以 UTC 存储，只在展示层转换为本地时间。
2. **使用带时区的 datetime 对象**：在 Python 中始终使用 `datetime.now(timezone.utc)` 而非 `datetime.now()`。
3. **配置服务器时区**：确保 {database} 服务器时区设为 UTC，以获得一致的行为。
4. **未来事件**：对将来发生的事件（如定时任务）使用带时区的时间戳。

## 另请参阅

- [类型映射](mapping.md) —— 类型转换表
- [核心：自定义类型](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/custom_types)

💡 *AI Prompt:* "{database} 中 TIMESTAMP 与 TIMESTAMPTZ 有什么区别？"
