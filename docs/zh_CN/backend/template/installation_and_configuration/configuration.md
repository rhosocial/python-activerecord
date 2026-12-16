# 连接配置

## 基础配置选项

| 参数 | 类型 | 默认值 | 说明 |
|-----------|------|---------|-------------|
| host | str | localhost | {database} 服务器地址 |
| port | int | {port} | {database} 端口 |
| database | str | - | 数据库名 |
| username | str | - | 用户名 |
| password | str | - | 密码 |

## 高级配置选项

```python
from rhosocial.activerecord.backend.impl.{backend} import (
    {Backend}Backend,
    {Backend}ConnectionConfig,
)

config = {Backend}ConnectionConfig(
    # Basic configuration
    host='localhost',
    port={port},
    database='myapp',
    username='myuser',
    password='mypassword',

    # Connection options
    connect_timeout=10,
    read_timeout=30,
    write_timeout=30,
)

backend = {Backend}Backend(config)
backend.connect()
```

## 使用 YAML 配置

```yaml
# scenarios.yaml
scenarios:
  production:
    host: db.example.com
    port: {port}
    database: myapp_prod
    username: app_user
    password: ${DB_PASSWORD}

  development:
    host: localhost
    port: {port}
    database: myapp_dev
    username: dev_user
    password: dev_password
```

💡 *AI Prompt:* "生产部署中最重要的连接参数有哪些？"
