# 命令行界面

## 概述

每个 {backend} 后端都包含用于数据库操作的命令行界面（CLI）。CLI 提供查询、内省和管理 {database} 数据库的命令，无需编写 Python 代码。

CLI 命令分为两类：

1. **后端特有命令** —— `{database}` 独有的操作（query、introspect、info、status）
2. **核心继承命令** —— 所有后端共享（named-expression、named-procedure、named-procedure-graph、named-migration、named-connection）

## 调用方式

安装包时会一并安装 `rhosocial-activerecord-{backend}` 命令：

```bash
pip install rhosocial-activerecord-{backend}
```

然后直接调用命令：

```bash
rhosocial-activerecord-{backend} <command> [options]
```

该命令在 `pyproject.toml` 中注册，等价于 `python -m rhosocial.activerecord.backend.impl.{backend}`。

## 输出格式

CLI 通过 `-o` / `--output` 选项支持多种输出格式：

| 格式 | 说明 | 需要 Rich |
|--------|-------------|---------------|
| `table` | 带边框的人类可读表格（默认） | 是 |
| `json` | 对象的 JSON 数组 | 否 |
| `csv` | 逗号分隔值 | 否 |
| `tsv` | 制表符分隔值 | 否 |

安装 Rich 时，`table` 格式提供带彩色边框的美化输出。Rich 不可用时，CLI 自动回退到 `json` 格式。

### Rich 集成

CLI 与 [Rich](https://github.com/Textualize/rich) 库集成以增强终端输出：

- **彩色边框**：表格边框使用 Unicode 制表符
- **ASCII 回退**：使用 `--rich-ascii` 强制 ASCII 边框（`+`、`-`、`|`）
- **自动检测**：未安装 Rich 时自动回退到 JSON 输出

```bash
# Default table output (Unicode borders)
rhosocial-activerecord-{backend} query ... "SELECT * FROM users;"

# ASCII borders (for terminals without Unicode support)
rhosocial-activerecord-{backend} query ... --rich-ascii "SELECT * FROM users;"

# Force JSON output
rhosocial-activerecord-{backend} query ... -o json "SELECT * FROM users;"
```

### 输出示例

**表格格式（默认）：**
```
┌─────┬─────────┬───────┐
│ id  │ name    │ email │
├─────┼─────────┼───────┤
│ 1   │ Alice   │ a@x   │
│ 2   │ Bob     │ b@x   │
└─────┴─────────┴───────┘
```

**JSON 格式：**
```json
[
  {"id": 1, "name": "Alice", "email": "a@x"},
  {"id": 2, "name": "Bob", "email": "b@x"}
]
```

**CSV 格式：**
```csv
id,name,email
1,Alice,a@x
2,Bob,b@x
```

**TSV 格式：**
```tsv
id	name	email
1	Alice	a@x
2	Bob	b@x
```

## 后端特有命令

这些命令由 {backend} 后端实现，直接与 `{database}` 交互：

| 命令 | 说明 | 需要连接 |
|---------|-------------|-------------------|
| `info` | 显示环境与协议信息 | 否 |
| `query` | 执行 SQL 查询 | 是 |
| `introspect` | 数据库内省（表、列、索引等） | 是 |
| `status` | 显示服务器状态与配置 | 是 |

### info

显示环境信息。连接是可选的：没有连接时，能力与建议报告仍会基于已构造的方言计算，只是省略实时服务器版本与变量。

```bash
rhosocial-activerecord-{backend} info
rhosocial-activerecord-{backend} info -o json     # full structured report
rhosocial-activerecord-{backend} info -v          # per-protocol detail
rhosocial-activerecord-{backend} info -vv         # per-method detail
```

`--output json` 报告包含以下部分：

| 部分 | 内容 |
|---------|---------|
| `database` | 后端类型、版本、`version_tuple`、`connected` |
| `server` | `version`、`variables`、它们的 `source`、`connected`。变量来自后端现有的状态内省器（如 `SHOW VARIABLES`、`pg_settings`、`sys.configurations`、`V$PARAMETER`、PRAGMA）；没有此类设施的后端会报告空的 `variables` 映射并附说明。 |
| `features` | 后端特有的附加项（扩展、pragma 等） |
| `capabilities` | 能力支持矩阵，按协议家族分组。每个协议有 `supported`、`total`、`percentage` 和 `origin` |
| `suggestions` | 方言实现的 `*SuggestionSupport` 协议 |
| `protocols` | `capabilities` 的兼容别名（保留一个发布周期） |

能力的 `origin` 回答"是谁实现的"：`reuse`（从核心原样继承）、`override`（核心已定义但后端替换了它）、`proprietary`（仅后端独有的能力）。`not-supported` 表示方言未实现该协议。Rich（默认表格）显示会在方括号中列出每个协议的 origin，并显示一个 "Suggestion Support" 区块。

每个后端在自己的 CLI README 中记录其服务器变量来源。

### query

直接执行 SQL 查询：

```bash
rhosocial-activerecord-{backend} query \
    --host localhost --port {port} --database mydb \
    --user root --password secret \
    "SELECT * FROM users LIMIT 10"
```

### introspect

检查数据库元数据：

```bash
# List all tables
rhosocial-activerecord-{backend} introspect tables \
    --host localhost --port {port} --database mydb

# List columns
rhosocial-activerecord-{backend} introspect columns users \
    --host localhost --port {port} --database mydb
```

#### 内省类型

每个后端支持的内省类型不同：

| 类型 | 说明 | 名称参数 |
|------|-------------|------|
| `tables` | 列出所有表 | 不接受 |
| `views` | 列出所有视图，或描述其中一个 | 可选（视图） |
| `columns` | 列出某表的列 | 必填（表） |
| `indexes` | 列出某表的索引 | 必填（表） |
| `foreign-keys` | 列出某表的外键 | 必填（表） |
| `triggers` | 列出触发器，可指定某张表 | 可选（表） |
| `database` | 数据库信息 | 不接受 |

每种类型只报告一种目录项；没有合并的逐表报告，因此要描述一张表，请分别请求它的 `columns`、`indexes` 和 `foreign-keys`。

某个类型无法使用的名称是错误（退出码 2），绝不会被静默忽略。

后端特有的类型记录在各后端自己的 CLI 文档中——`src/rhosocial/activerecord/backend/impl/{backend}/cli/README.md`——而不是在这里再列一份，因为第二份手工维护的列表就是第二个会落后的东西。

### status

显示服务器状态：

```bash
rhosocial-activerecord-{backend} status \
    --host localhost --port {port} --database mydb
```

## 核心继承命令

这些命令**继承自核心 `python-activerecord` 库**，在所有后端上行为一致。后端 CLI 只是委托给共享的核心基础设施：

```
Backend CLI adapter (thin wrapper)
    └── Core CLI helper (shared logic)
        ├── Resolver — loads Python callables by fully-qualified name
        ├── Runner — executes with transaction management
        └── CLI adapter — argument parsing and output
```

### 为什么使用命名功能？

命名功能让你**把复杂配置编码为单个名字**，避免冗长的命令行参数，并支持仅靠 CLI 标志无法表达的参数组合。

**命名连接（Named Connection）** —— 封装所有连接参数：

```bash
# Without named connection: long argument list
rhosocial-activerecord-{backend} query \
    --host prod-db.example.com --port 3306 --database myapp \
    --user readonly --password secret --charset utf8mb4 \
    --conn-param ssl-ca=/path/to/ca.pem \
    --conn-param ssl-cert=/path/to/client-cert.pem \
    --conn-param ssl-key=/path/to/client-key.pem \
    "SELECT * FROM users"

# With named connection: one name holds everything
rhosocial-activerecord-{backend} query \
    --named-connection myapp.connections.prod_readonly \
    "SELECT * FROM users"
```

**命名表达式（Named Expression）** —— 封装复杂的查询逻辑：

```bash
# Without named expression: complex SQL that's hard to shell-escape
rhosocial-activerecord-{backend} query \
    "SELECT u.name, COUNT(o.id) as order_count FROM users u LEFT JOIN orders o ON u.id = o.user_id WHERE o.created_at >= '2026-01-01' GROUP BY u.id HAVING COUNT(o.id) > 5 ORDER BY order_count DESC LIMIT 20"

# With named expression: one name, typed parameters
rhosocial-activerecord-{backend} named-expression \
    myapp.queries.high_value_customers \
    --param since=2026-01-01 --param min_orders=5
```

**命名过程（Named Procedure）** —— 封装多步骤工作流：

```bash
# Without named procedure: multiple sequential commands
rhosocial-activerecord-{backend} query "BEGIN TRANSACTION; ..."
rhosocial-activerecord-{backend} query "UPDATE inventory ..."
rhosocial-activerecord-{backend} query "INSERT INTO orders ..."
rhosocial-activerecord-{backend} query "COMMIT;"

# With named procedure: one command, transaction managed
rhosocial-activerecord-{backend} named-procedure \
    myapp.workflows.place_order \
    --param user_id=42 --param product_id=100 --param quantity=3
```

**命名迁移（Named Migration）** —— 封装带依赖关系的版本化模式变更：

```bash
rhosocial-activerecord-{backend} named-migration up add_users_table
rhosocial-activerecord-{backend} named-migration down add_users_table
```

| 功能 | 好处 |
|---------|------|
| 命名连接 | 把连接配置存进可版本控制的 Python 代码；跨脚本共享 |
| 命名表达式 | 封装复杂 SQL；类型安全的参数；跨工具复用 |
| 命名过程 | 多查询工作流，带事务管理；可并行执行 |
| 命名迁移 | 带依赖跟踪的版本化模式变更；支持 up/down |

### 命令参考

| 命令 | 来源模块 | 说明 |
|---------|--------------|-------------|
| `named-expression` | `backend.named_expression` | 执行 Python 中定义的类型安全参数化 SQL |
| `named-procedure` | `backend.named_expression.procedure` | 执行支持事务的多查询编排 |
| `named-procedure-graph` | `backend.named_expression.procedure` | 执行过程图（DAG 工作流） |
| `named-migration` | `backend.migration` | 执行带依赖跟踪的版本化模式变更 |
| `named-connection` | `backend.named_connection` | 管理与测试命名连接配置 |

### named-expression

执行命名表达式（Python 模块中定义的参数化 SQL）：

```bash
rhosocial-activerecord-{backend} named-expression <expression_name> \
    --host localhost --port {port} --database mydb
```

### named-procedure

执行命名过程：

```bash
rhosocial-activerecord-{backend} named-procedure <procedure_name> \
    --host localhost --port {port} --database mydb
```

### named-procedure-graph

执行过程图（DAG 工作流）：

```bash
rhosocial-activerecord-{backend} named-procedure-graph run <graph_name> \
    --host localhost --port {port} --database mydb \
    --params '{"month": "2026-04"}'
```

### named-migration

执行命名迁移：

```bash
# Run migration up
rhosocial-activerecord-{backend} named-migration up <migration_name> \
    --host localhost --port {port} --database mydb

# Run migration down
rhosocial-activerecord-{backend} named-migration down <migration_name> \
    --host localhost --port {port} --database mydb
```

### named-connection

管理与测试命名连接配置：

```bash
rhosocial-activerecord-{backend} named-connection <connection_name> \
    --params key=value
```

## 连接参数

所有需要数据库连接的命令都接受以下通用参数：

| 参数 | 说明 |
|----------|-------------|
| `--host` | 数据库服务器主机名 |
| `--port` | 数据库服务器端口 |
| `--database` | 数据库名 |
| `--user` | 认证用户名 |
| `--password` | 认证密码 |
| `--async` | 使用异步后端 |
| `--named-connection` | 使用命名连接配置 |
| `--conn-param` | 附加连接参数 |
| `--log-level` | 设置日志级别（DEBUG、INFO、WARNING、ERROR） |

### 后端特有的连接参数

部分后端有额外的连接参数：

| 后端 | 额外参数 |
|---------|----------------|
| MySQL | `--charset` |
| PostgreSQL | （无额外参数） |
| SQL Server | `--trusted-connection`、`--driver`、`--encrypt`/`--no-encrypt`、`--trust-server-certificate` |
| Oracle | `--service`（别名 `--database`）、`--mode`（thin/thick） |
| Firebird | `--charset`、`--role` |

## 全局选项

| 选项 | 说明 |
|--------|-------------|
| `-h`、`--help` | 显示帮助信息并退出 |
| `--log-level` | 设置日志级别（DEBUG、INFO、WARNING、ERROR） |

## 架构

CLI 在所有后端上遵循一致的架构：

```
backend/impl/<backend>/
├── __main__.py          # Entry point, builds parser, dispatches to handlers
└── cli/
    ├── __init__.py      # COMMAND_NAMES list, register_commands()
    ├── connection.py    # Connection argument parsing and backend creation
    ├── output.py        # Output format providers (Rich/JSON/CSV/TSV)
    │
    │   # Backend-specific commands
    ├── info.py          # 'info' command handler
    ├── query.py         # 'query' command handler
    ├── introspect.py    # 'introspect' command handler
    ├── status.py        # 'status' command handler
    │
    │   # Core inherited commands (thin adapters)
    ├── named_expression.py      # Delegates to core named_expression.cli
    ├── named_procedure.py       # Delegates to core named_expression.procedure.cli
    ├── named_procedure_graph.py # Delegates to core named_expression.procedure.cli
    ├── named_migration.py       # Delegates to core migration.cli
    └── named_connection.py      # Delegates to core named_connection.cli
```

## 另请参阅

- [安装指南](../installation_and_configuration/installation.md) —— 安装说明
- [连接管理](../installation_and_configuration/pool.md) —— 连接配置
- [核心命名功能](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US) —— 命名连接、表达式、过程、迁移文档

💡 *AI Prompt:* "如何从命令行列出 {database} 数据库中的所有表？"
