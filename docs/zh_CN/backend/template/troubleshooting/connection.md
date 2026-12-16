# 连接错误

## 概述

连接错误是使用数据库时最常见的问题。本文档介绍错误诊断与自动恢复策略。

## 连接被拒绝

**症状**：连接时出现 `ConnectionRefusedError` 或类似错误。

**常见原因**：
- {database} 服务器未运行
- 主机或端口错误
- 防火墙拦截连接

**解决方案**：
```bash
# Verify {database} is running
{check-command}

# Test connectivity
telnet localhost {port}
```

## 认证失败

**症状**：带认证信息的 `OperationalError`。

**常见原因**：
- 用户名或密码错误
- 用户没有访问数据库的权限
- 认证方式不匹配

**解决方案**：
```bash
# Test credentials manually
{connect-command}
```

## 连接超时

**症状**：N 秒后超时。

**常见原因**：
- 服务器过载
- 网络延迟过高
- `connect_timeout` 太小

**解决方案**：增大超时或检查服务器健康状况：
```python
config = {Backend}ConnectionConfig(
    host='localhost',
    port={port},
    database='myapp',
    username='app',
    password='secret',
    connect_timeout=30,  # Increase timeout
)
```

## SSL 连接错误

**症状**：连接期间出现 SSL 相关错误。

**常见原因**：
- 自签名证书
- 服务器未配置 SSL
- SSL 参数错误

**解决方案**：见 [SSL/TLS 配置](../installation_and_configuration/ssl.md)。

## 连接丢失与自动恢复

### 常见场景

- 网络中断
- {database} 服务器重启
- 空闲连接超时
- 服务器端杀死连接

### 自动恢复机制

rhosocial-activerecord 提供双层恢复机制：

**方案 A：查询前检查**

执行查询前，检查连接是否仍然存活：

```python
backend = {Backend}Backend(config)
backend.connect()

# Check connection before query
if not backend.is_connected():
    backend.connect()

# Execute query
result = User.query().all()
```

**方案 B：错误重试**

捕获连接错误并重连重试：

```python
import time

def execute_with_retry(func, max_retry=3):
    for attempt in range(max_retry):
        try:
            return func()
        except Exception as e:
            if _is_connection_error(e) and attempt < max_retry - 1:
                time.sleep(0.1 * (attempt + 1))
                backend.connect()
                continue
            raise
```

### 手动保活

对于长时间运行的应用，定期 ping 数据库：

```python
import time

def keep_alive(backend, interval=300):
    """Ping the database every N seconds."""
    while True:
        time.sleep(interval)
        if not backend.is_connected():
            backend.connect()
```

## 最佳实践

1. **配置超时**：设置合适的 `connect_timeout` 与 `read_timeout`
2. **监控连接**：跟踪连接状态并记录断连
3. **使用连接池**：高并发场景使用连接池
4. **多进程 Worker**：每个进程应拥有自己的连接

## 错误码参考

<!-- 记录后端特有的错误码。示例：

### MySQL 错误码

| 错误码 | 含义 | 解决方案 |
|------|---------|----------|
| 2003 | 无法连接服务器 | 检查主机、端口、防火墙 |
| 1045 | 访问被拒绝 | 检查用户名、密码 |
| 2003 | 连接超时 | 增大超时、检查服务器 |
| 2026 | SSL 连接错误 | 检查 SSL 配置 |
| 2013 | 连接丢失 | 检查服务器、网络 |

### PostgreSQL SQLSTATE 错误码

| 错误码 | 含义 | 解决方案 |
|------|---------|----------|
| 08001 | SQLCLIENT 无法建立 SQLCONNECTION | 检查主机、端口、防火墙 |
| 08006 | 连接失败 | 检查服务器、网络 |
| 08001 | sqlclient 无法建立 sqlconnection | 检查凭据 |
| 57P01 | 管理员关闭 | 重启服务器 |

-->

## 另请参阅

- [SSL/TLS 配置](../installation_and_configuration/ssl.md) —— 安全连接
- [连接管理](../installation_and_configuration/pool.md) —— 连接生命周期
