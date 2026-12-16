# 支持的版本

## {database} 版本支持

| {database} 版本 | 支持状态 | 备注 |
|-------------------|----------------|-------|
| x.x | 支持 | |
| x.x | 推荐 | |

## Python 版本要求

| Python 版本 | 支持状态 |
|---------------|----------------|
| 3.8 | 支持 |
| 3.9 | 支持 |
| 3.10 | 支持 |
| 3.11 | 支持 |
| 3.12 | 支持 |
| 3.13 | 支持 |
| 3.14 | 支持 |

## 数据库驱动

每个后端使用特定的数据库驱动。驱动负责 Python 与数据库服务器之间的底层通信。

| 后端 | 同步驱动 | 异步驱动 | 包 |
|---------|-------------|--------------|---------|
| MySQL | `mysql.connector` | `mysql.connector.aio` | `mysql-connector-python` |
| PostgreSQL | `psycopg` | `psycopg` (AsyncConnection) | `psycopg` |
| SQLite | `sqlite3` (stdlib) | `aiosqlite` | `aiosqlite`（仅异步） |
| MariaDB | `mariadb` | `mariadb` (asyncConnect) | `mariadb` (v2.0.0+) |
| SQL Server | `pyodbc` | `aioodbc` | `pyodbc` + `aioodbc`（异步） |
| Oracle | `oracledb` | `oracledb` (thin mode) | `oracledb` |

### 驱动备注

- **MySQL**：`mysql-connector-python` 同时包含同步与异步支持，无需单独的异步包。
- **PostgreSQL**：`psycopg`（v3+）是原生支持异步的现代驱动，同一个库同时处理同步与异步。
- **SQLite**：同步驱动（`sqlite3`）属于 Python 标准库。异步需单独安装 `aiosqlite`。
- **MariaDB**：异步支持需要 `mariadb` v2.0.0+。更早的版本只支持同步。
- **SQL Server**：需要两个包——同步用 `pyodbc`，异步用 `aioodbc`。
- **Oracle**：`oracledb` 在 thin 模式下原生支持同步与异步（无需 Oracle Client）。

## 依赖要求

| 依赖 | 版本 | 备注 |
|-----------|---------|-------|
| rhosocial-activerecord | >=1.0.0 | 核心库 |
| {driver-package} | >=x.x.x | {database} 驱动 |

⚠️ **重要**：此后端只支持 {driver-package}，不支持其他驱动。

## 另请参阅

- [安装指南](../installation_and_configuration/installation.md) —— 安装说明
- [简介](README.md) —— 同步/异步架构与驱动要求

💡 *AI Prompt:* "与该后端相关的 {database} 各版本之间有什么区别？"
