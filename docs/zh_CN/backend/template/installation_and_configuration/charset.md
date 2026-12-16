# 字符集 / 编码

## 概述

正确配置字符集对于处理多语言文本、表情符号以及确保排序行为符合预期至关重要。{database} 支持多种字符集与排序规则。

## 常见字符集

| 字符集 | 说明 | 表情符号支持 |
|--------------|-------------|---------------|
| utf8mb4 | UTF-8 编码，最多 4 字节 | ✅ 支持 |
| utf8 | UTF-8 编码，最多 3 字节 | ❌ 不支持 |

## 配置方式

### 1. 连接级配置

创建后端时指定字符集：

```python
backend = {Backend}Backend(
    host='localhost',
    port={port},
    database='myapp',
    username='user',
    password='password',
    charset='utf8mb4',
)
```

### 2. 数据库级配置

```sql
CREATE DATABASE myapp CHARACTER SET utf8mb4;
```

### 3. 表级配置

```sql
CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(255)
) DEFAULT CHARSET=utf8mb4;
```

## 最佳实践

1. **统一字符集**：在数据库、表和列上一致使用 `utf8mb4`，避免转换问题
2. **选择合适的排序规则**：中文应用请参考 {database} 特有的排序规则选项
3. **注意索引长度**：使用多字节字符集时，部分数据库对索引长度有限制

💡 *AI Prompt:* "字符集（character set）和排序规则（collation）有什么区别？"
