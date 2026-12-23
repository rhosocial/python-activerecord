# SSL/TLS 配置

## 概述

当 {database} 服务器持有有效的 CA 签名证书时，客户端无需指定 SSL 参数即可连接——SSL 默认启用。

## 基本用法

```python
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend

# When server certificate is signed by a trusted CA, no additional config needed
backend = {Backend}Backend(
    host='db.example.com',
    port={port},
    database='myapp',
    username='user',
    password='password',
)
backend.connect()
```

## SSL 配置参数

| 参数 | 类型 | 默认值 | 说明 |
|-----------|------|---------|-------------|
| ssl_ca | str | - | CA 证书路径 |
| ssl_cert | str | - | 客户端证书路径 |
| ssl_key | str | - | 客户端私钥路径 |
| ssl_verify_cert | bool | True | 是否验证服务器证书 |
| ssl_verify_identity | bool | False | 是否验证服务器身份 |

## 自签名证书

使用自签名证书时需要额外配置：

```python
config = {Backend}ConnectionConfig(
    host='db.example.com',
    port={port},
    database='myapp',
    username='user',
    password='password',
    ssl_ca='/path/to/self-signed-ca.pem',
    ssl_verify_cert=False,
)

backend = {Backend}Backend(config)
```

💡 *AI Prompt:* "SSL、TLS 和 SSH 有什么区别？为什么数据库连接需要 SSL？"
