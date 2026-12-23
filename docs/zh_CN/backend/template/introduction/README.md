# 简介

## {database} 后端概述

`rhosocial-activerecord-{backend}` 是 rhosocial-activerecord 核心库的 {database} 数据库后端实现。它提供完整的 ActiveRecord 模式支持，并针对 {database} 数据库特性做了专门优化。

## 同步与异步

{backend} 后端同时提供同步与异步 API，两者功能等价。本文档通篇使用同步示例，但异步 API 的用法完全相同——只需把方法调用换成对应的异步版本。

### 命名约定

框架在所有后端上使用一致的命名约定：

| 组件 | 同步 | 异步 |
|-----------|------|-------|
| 后端类 | `{Backend}Backend` | `Async{Backend}Backend` |
| 事务管理器 | `{Backend}TransactionManager` | `Async{Backend}TransactionManager` |
| 连接配置 | `{Backend}ConnectionConfig` | `{Backend}ConnectionConfig`（共用） |
| 方言 | `{Backend}Dialect` | `{Backend}Dialect`（共用） |

连接配置与方言由同步和异步共用——它们是纯数据对象，不是活动连接。

### 模型层

模型层提供两个基类，方法名完全相同但调用约定不同：

| 操作 | `ActiveRecord`（同步） | `AsyncActiveRecord`（异步） |
|-----------|----------------------|----------------------------|
| 查找单个 | `find_one()` | `async find_one()` |
| 查找全部 | `find_all()` | `async find_all()` |
| 保存 | `save()` | `async save()` |
| 删除 | `delete()` | `async delete()` |
| 查询构造器 | `.query()` → `ActiveQuery` | `.query()` → `AsyncActiveQuery` |

方法名**完全相同**——没有 `a` 前缀的约定。区别在类级别，而非方法级别。

### 配置

```python
# Synchronous
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.backend.impl.{backend} import {Backend}Backend, {Backend}ConnectionConfig

class User(ActiveRecord):
    ...

User.configure({Backend}ConnectionConfig(...), {Backend}Backend)
user = User.find_one(1)

# Asynchronous
from rhosocial.activerecord.model import AsyncActiveRecord
from rhosocial.activerecord.backend.impl.{backend} import Async{Backend}Backend, {Backend}ConnectionConfig

class User(AsyncActiveRecord):
    ...

User.configure({Backend}ConnectionConfig(...), Async{Backend}Backend)
user = await User.find_one(1)
```

### 异步驱动要求

每个后端使用特定的异步驱动。有些后端的同步与异步共用同一个库；另一些则需要单独的异步包：

| 后端 | 同步驱动 | 异步驱动 | 说明 |
|---------|-------------|--------------|-------|
| MySQL | `mysql-connector-python` | `mysql.connector.aio` | 同一个包，子模块 |
| PostgreSQL | `psycopg` | `psycopg` (AsyncConnection) | 同一个库，异步 API |
| MariaDB | `mariadb` | `mariadb` (asyncConnect) | 同一个库，v2.0.0+ |
| SQL Server | `pyodbc` | `aioodbc` | 独立的异步封装 |
| Oracle | `oracledb` | `oracledb` (thin mode) | 同一个库，原生异步 |

**重要**：部分后端会延迟加载其异步组件，以免在只用同步 API 时也要求安装异步驱动包。如果导入 `Async{Backend}Backend` 时未安装异步驱动，会在导入时得到 `ImportError`。

## 快速链接

- **[与核心库的关系](./relationship.md)**：了解 {backend} 后端如何与核心库协作
- **[支持的版本](./supported_versions.md)**：查看支持的 {database}、Python 与依赖版本

## 已知限制与怪癖

每个数据库都有不同于 SQL 标准的行为。本节记录 {database} 特有的、可能出乎你意料的怪癖。

<!-- 在下方填写后端特有的怪癖。常见后端的示例：

### MySQL

| 怪癖 | 说明 |
|-------|-------------|
| 无 RETURNING 子句 | MySQL 不支持 RETURNING。upsert 请用 `ON DUPLICATE KEY UPDATE`。 |
| 无 MERGE 语句 | 改用 `INSERT ... ON DUPLICATE KEY UPDATE` 或 `REPLACE INTO`。 |
| upsert 的 affected_rows | `ON DUPLICATE KEY UPDATE` 发生更新时返回 affected_rows=2（插入为 1）。 |
| 无变化的 UPDATE | 把列设为其当前值的 `UPDATE` 返回 affected_rows=0（而不是 1）。 |
| NO_BACKSLASH_ESCAPES | 启用该 SQL 模式时，反斜杠被视为普通字符。 |
| 批量插入的 lastrowid | `lastrowid` 仅在自增的单行插入时可靠。 |

### PostgreSQL

| 怪癖 | 说明 |
|-------|-------------|
| SERIAL 与 IDENTITY | `SERIAL` 隐式创建序列；`IDENTITY`（10+）是 SQL 标准做法。 |
| 单个 ON CONFLICT | PostgreSQL 每条 INSERT 语句只允许一个 `ON CONFLICT` 子句。 |
| RETURNING 与 affected_rows | 使用 RETURNING 时，`cursor.rowcount` 的 `affected_rows` 可能为 0——数据在结果集中。 |
| SERIALIZABLE 使用谓词锁 | 真正的可串行化，而不只是快照隔离。可能抛序列化失败。 |
| 异步单连接 | `psycopg` 异步后端在同一连接内不能用 `asyncio.gather` 并发。 |

### SQLite

| 怪癖 | 说明 |
|-------|-------------|
| 有限的 ALTER TABLE | 没有 ALTER COLUMN；RENAME COLUMN 需要 3.25.0+；DROP COLUMN 需要 3.35.0+ |
| 无 DEFAULT 的 NOT NULL | 不能添加无 DEFAULT 的 NOT NULL 列（3.37.0+ 的 STRICT 表除外） |
| DELETE FROM 不回收空间 | 用 VACUUM 回收空间；VACUUM 不能在事务内运行 |
| AUTOINCREMENT | 仅用于 `INTEGER PRIMARY KEY`；防止 rowid 复用但增加存储 |
| 无 CASCADE/RESTRICT | DROP TABLE 不支持 CASCADE 或 RESTRICT 关键字 |
| 类型亲和性 | 所有字符串类型（CHAR/VARCHAR/TEXT）都具有 TEXT 亲和性 |

### SQL Server

| 怪癖 | 说明 |
|-------|-------------|
| @@IDENTITY 与 SCOPE_IDENTITY() | 后端使用 @@IDENTITY，可能返回触发器生成的值 |
| OUTPUT 子句 | SQL Server 用 OUTPUT 而非 RETURNING 取回 DML 结果 |
| OFFSET FETCH 需要 2012+ | 2012 之前的版本分页需要 ROW_NUMBER() |
| SET NOCOUNT ON | 启用时 cursor.rowcount 可能返回 -1 |

### Oracle

| 怪癖 | 说明 |
|-------|-------------|
| ROWNUM 分页 | 12c 之前使用 ROWNUM（不支持 offset）；12c+ 使用 FETCH FIRST/OFFSET |
| 序列实现自增 | 使用 NEXTVAL/CURRVAL；序列不归表列所有 |
| RETURNING INTO 语法 | 需要输出绑定变量，而非简单的 RETURNING |
| 空字符串 = NULL | Oracle 把空字符串视为 NULL |
| 无原生 BOOLEAN | 通过适配器模拟（通常为 1/0） |
| CURRVAL 需要 NEXTVAL | 会话中必须先调用 NEXTVAL 才能用 CURRVAL |

### MariaDB

| 怪癖 | 说明 |
|-------|-------------|
| RETURNING 不适用于 UPDATE | RETURNING 适用于 INSERT/DELETE/REPLACE（10.5+），但不适用于 UPDATE |
| REPLACE INTO 改变 AUTO_INCREMENT | 删除并重新插入行，改变 AUTO_INCREMENT 值 |
| 系统版本表 | 10.3+ 支持 `WITH SYSTEM VERSIONING` 以处理时态数据 |
| OR REPLACE | 表、触发器和例程支持 `CREATE OR REPLACE` |
| 版本边界与 MySQL 不同 | CTE 自 10.2 起，窗口函数自 10.2 起，等等 |

-->

💡 *AI Prompt:* "什么是 ActiveRecord 模式？它与 DataMapper 模式有何不同？"
