# 自定义后端 (Custom Backend)

要支持新的数据库（如 PostgreSQL, MySQL），你需要：

1.  **继承 `SQLDialectBase`**: 定义该数据库特定的 SQL 语法（引号风格、类型映射）。
2.  **继承 `StorageBackend`**: 实现 `connect`, `execute`, `fetch`, `introspect_and_adapt` 等底层 I/O 操作。

## 后端自适配 (introspect_and_adapt)

`introspect_and_adapt()` 方法是后端实现 sync/async 对称性的关键。它在模型配置时自动调用，确保后端能够根据实际数据库服务器版本调整其行为：

1. **连接数据库**（如尚未连接）
2. **查询实际服务器版本**
3. **重新初始化方言和类型适配器**以匹配实际版本

例如，MySQL 5.6 不支持 JSON 类型，而 MySQL 8.0 支持。通过 `introspect_and_adapt()`，后端可以查询实际版本并相应调整其功能支持。

对于不需要版本特定适配的后端（如 SQLite、Dummy），可以实现为空操作（no-op）。

### 版本检测行为

`get_server_version()` 方法负责获取数据库服务器版本。**重要变更**：当版本检测失败时，该方法会抛出 `OperationalError` 异常，而非返回默认值。

```python
from rhosocial.activerecord.backend.errors import OperationalError

try:
    version = backend.get_server_version()
except OperationalError as e:
    # 版本检测失败，需要处理错误
    print(f"无法获取数据库版本: {e}")
```

这种设计确保了问题能够被及早发现，而非被掩盖。返回默认版本号可能导致：
- 后续操作在不受支持的数据库版本上执行
- 难以追踪的隐蔽错误
- 用户体验下降

在实现自定义后端时，请确保：
1. 版本检测逻辑足够健壮
2. 提供有意义的错误信息
3. 考虑连接状态对版本检测的影响

## 连接配置类

除了方言和后端 I/O 实现，后端还通常需要一个**连接配置类**（`*ConnectionConfig`），用于描述建立数据库连接所需的参数。配置类与 `ConnectionConfig`（后端）配合使用：模型通过 `.configure(config, backend)` 将两者绑定。

### 配置类架构

连接配置遵循与表达式系统相同的「通用 / 特定后端」分层：

1. **通用基类 `ConnectionConfig`**（`backend/config.py`）：只包含真正通用的最小参数集（`host`、`port`、`database`、`username`/`password`、`options`）。它是所有后端配置的基类。
2. **通用能力 Mixin**：核心包提供可复用的能力混入，后端按需组合：
   - `BasicConnectionMixin` — 基础连接参数
   - `ConnectionPoolMixin` — 连接池选项（`pool_size`、`pool_timeout`、`pool_pre_ping` 等）
   - `SSLMixin` — SSL/TLS 选项
   - `CharsetMixin` — 字符集与排序规则
   - `TimezoneMixin` — 时区处理
   - `VersionMixin` — 版本信息
   - `LoggingMixin` — 日志选项
3. **后端特定配置类**：后端继承 `ConnectionConfig` 并混入所需 Mixin，再叠加数据库私有参数。

```python
from typing import Optional

from rhosocial.activerecord.backend.config import (
    CharsetMixin,
    ConnectionConfig,
    ConnectionPoolMixin,
    LoggingMixin,
    SSLMixin,
    TimezoneMixin,
    VersionMixin,
)

class MySQLConnectionConfig(
    ConnectionConfig,
    ConnectionPoolMixin, SSLMixin, CharsetMixin,
    TimezoneMixin, VersionMixin, LoggingMixin,
):
    auth_plugin: Optional[str] = None   # MySQL 特定参数
    autocommit: bool = True
    ...
```

### 配置类协议

与方言协议类似，配置能力也通过协议声明，便于能力检测与类型检查：

| 协议 | 对应 Mixin | 描述 |
|------|-----------|------|
| `BasicConnectionProtocol` | `BasicConnectionMixin` | 基础连接参数 |
| `ConnectionPoolProtocol` | `ConnectionPoolMixin` | 连接池选项 |
| `SSLProtocol` | `SSLMixin` | SSL/TLS 选项 |
| `CharsetProtocol` | `CharsetMixin` | 字符集与编码 |
| `TimezoneProtocol` | `TimezoneMixin` | 时区选项 |
| `VersionProtocol` | `VersionMixin` | 版本信息 |
| `LoggingProtocol` | `LoggingMixin` | 日志选项 |

### 配置类的通用接口

所有配置类（通过 `ConfigProtocol` / `BaseConfig`）提供三个核心方法：

```python
config = MySQLConnectionConfig(host="db.example.com", database="shop")

# 1. 转字典（排除 None，可用于传参或调试；注意：包含明文密码）
params = config.to_dict()

# 2. 克隆并修改（返回新实例，原实例不变）
dev_config = config.clone(database="shop_dev")

# 3. 从环境变量创建（前缀 + 大写字段名，如 MYSQL_HOST）
config = MySQLConnectionConfig.from_env(prefix="MYSQL_")
```

### 后端特定配置类示例

| 后端 | 配置类 | 特有参数 |
|------|--------|----------|
| SQLite | `SQLiteConnectionConfig` | `database`（默认内存库）、PRAGMA 参数、`uri`、`cached_statements`、`autocommit` |
| MySQL | `MySQLConnectionConfig` | `auth_plugin`、`init_command`、`use_pure`、`get_warnings` |
| PostgreSQL | `PostgresConnectionConfig` | 连接参数、类型适配器选项 |

SQLite 还提供便捷子类：`SQLiteInMemoryConfig`（内存数据库）与 `SQLiteTempFileConfig`（临时文件数据库）。

### 使用示例

```python
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.model import ActiveRecord

# 构建配置并绑定到模型
config = SQLiteConnectionConfig(database=":memory:")
ActiveRecord.configure(config, SQLiteBackend)

# 后端特定子类
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteInMemoryConfig
ActiveRecord.configure(SQLiteInMemoryConfig(), SQLiteBackend)
```

> **注意**：`to_dict()` 返回的字典包含 `password` 字段的明文值，**不应**记录日志或序列化到不安全的目的地。

## 参考实现

我们推荐参考 `src/rhosocial/activerecord/backend/impl/` 下现有的实现：

*   **`dummy`**: 一个全功能的后端，用于测试 SQL 生成而无需真实数据库。它展示了如何使用标准混入 (Mixins) 实现 **所有** 支持的协议。
*   **`sqlite`**: 一个真实世界的实现，处理了版本特定的特性支持（例如，检查 SQLite 版本以支持 CTE）。

## 基于协议的方言系统

方言系统严重依赖于 `src/rhosocial/activerecord/backend/dialect/protocols.py` 中定义的 **协议 (Protocols)**。这些协议（如 `WindowFunctionSupport`, `CTESupport`）定义了数据库的能力。

一个协议由三类契约组成，各自回答不同的问题，不可混用：

| 契约 | 形态 | 回答的问题 |
|------|------|-----------|
| 支持开关 (`supports_*`) | 无参数，返回 `bool` | 这个方言整体上能否构造该特性 |
| 验证函数 (`validate_*`) | `(self, expr)`，返回 `True` 或抛验证异常 | 这个具体节点对该方言是否合法 |
| 格式化函数 (`format_*`) | 接收节点及后端专属选项 | 这一条语句如何拼写 |

验证函数有四条规则：

1. 名称以 `validate_` 开头，且**全局唯一**——它回答的是整个框架层面的一个问题，不是每个后端各有一份。
2. 签名是 `(self, expr)`；`expr` 的类型标注与调用它的 `format_*` 保持一致。成功返回 `True`，失败抛出验证异常，**不返回 `False` 让调用方自行判断**。
3. 验证函数**一事一验**：函数体只保留一个条件，圈复杂度维持在 1；第二条规则就另立一个验证函数。
4. 验证函数在 `format_*` 中、拼写之前调用；具体后端若规则不同，覆盖同名方法，不另起新名字。

上述四条对**所有** `validate_*` 一律适用，**不设例外**。现有返回拼写字符串或 `None` 的旧方法必须迁移：
校验只回答真假，拼写交给 `format_*`。

### Dummy 方言：一个完整的范例

`DummyDialect` (`src/rhosocial/activerecord/backend/impl/dummy/dialect.py`) 是一个极好的学习资源，因为它支持 **除内省协议以外的所有协议**（内省协议需要真实数据库连接，而 Dummy 不对应真实数据库）。

> **注意**："Dummy" 是指用于测试的逻辑数据库，而非 MySQL 或 PostgreSQL 这样的具体数据库产品。因此，内省协议（用于查询实际数据库元数据）不适用于 Dummy。

注意它是如何简单地混入标准实现的：

```python
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.dialect.mixins import CTEMixin, WindowFunctionMixin
from rhosocial.activerecord.backend.dialect.protocols import (
    AdvancedGroupingSupport,
    CTESupport,
    WindowFunctionSupport,
)

class DummyDialect(
    SQLDialectBase,
    # 通过 Mixins 引入标准实现
    WindowFunctionMixin, CTEMixin,
    # 协议定义用于类型检查
    WindowFunctionSupport, CTESupport, AdvancedGroupingSupport,
):
    # 特性标志
    def supports_window_functions(self) -> bool:
        return True

    def supports_basic_cte(self) -> bool:
        return True
```

### 实现策略

在实现自定义方言时（例如为 MySQL 或 PostgreSQL），请遵循以下策略：

1.  **检查基类协议**: 查看 `src/rhosocial/activerecord/backend/dialect/protocols.py` 以了解特性需要哪些方法。
2.  **评估默认实现**: 检查 `src/rhosocial/activerecord/backend/dialect/mixins.py`（或基类）。基类实现通常足以应对标准 SQL。
3.  **如果兼容则混入**: 如果标准 SQL 行为适用于您的数据库，只需继承相应的 `Mixin`（例如 `WindowFunctionMixin`）并将特性标志设置为 `True`。
4.  **仅在必要时自定义实现**: 如果您的数据库使用非标准语法，**只有在那时** 您才应该手动实现协议方法。

### 协议命名原则

在为您自己的自定义后端实现协议时，请遵循以下原则：

#### 1. 通用协议不使用后端前缀

通用协议（如 `WindowFunctionSupport`、`TableSupport`、`IndexSupport`）定义在 `rhosocial.activerecord.backend.dialect.protocols` 中，**不应包含任何后端特定前缀**。

```python
from typing import Protocol

# ✅ 正确：通用协议
class WindowFunctionSupport(Protocol):
    def supports_window_functions(self) -> bool: ...

# ❌ 错误：包含后端前缀
class MySQLWindowFunctionSupport(Protocol): ...
```

#### 2. 后端特定协议必须有前缀

后端特定协议必须包含后端名称作为前缀（例如 `PostgresPartitionSupport`、`MySQLFullTextSearchSupport`）。

```python
from typing import Protocol

# ✅ 正确：后端特定协议有前缀
class PostgresPartitionSupport(Protocol): ...

# ❌ 错误：缺少前缀
class PartitionSupport(Protocol): ...
```

#### 3. 优先使用通用协议，其次后端特定协议

**如果通用协议已经定义了满足您需要的接口，请使用通用协议。** 仅在通用协议无法覆盖您数据库的特定语法时，才定义后端特定的接口。

```python
# 示例：MySQL 全文搜索
# 通用 FulltextIndexSupport 协议已经定义了 supports_fulltext_index
from typing import Protocol

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.dialect.protocols import FulltextIndexSupport

# ✅ 使用通用协议并设置版本检查
class MySQLDialect(
    SQLDialectBase,
    FulltextIndexSupport,  # 已经包含 supports_fulltext_index
):
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

# 仅在需要 MySQL 特定接口时创建 MySQLFullTextSearchSupport：
# - format_match_against() - MySQL MATCH...AGAINST 语法
# - format_fulltext_index_options() - WITH PARSER 等
class MySQLFullTextSearchSupport(Protocol):
    def format_match_against(self, expr) -> tuple: ...  # MySQL 特定
    def format_fulltext_index_options(self, expr) -> tuple: ...  # MySQL 特定
```

这一原则确保：
- **无接口重复**：每个接口只定义一次
- **职责清晰**：通用协议覆盖标准 SQL，后端特定协议覆盖差异
- **可维护性**：标准 SQL 的变更只需在一处进行

#### 4. 后端特定选项属于格式化接口，不属于能力开关

两种契约回答两个不同的问题，不能混用：

| 契约 | 形状 | 回答什么 |
|---|---|---|
| 能力开关（`supports_*`） | 无参数，返回 `bool` | 这个方言到底能不能构造该特性 |
| 格式化接口（`format_*`） | 接收表达式节点，外加后端特定选项 | 这一条语句怎么拼 |

带选项的能力开关等于"每次问都可能是不同的问题"，破坏了"同一方言问几次答案都一样"的规则。因此随语句变化的选项放在格式化接口上：

```python
from typing import Any, Dict, Optional, Protocol, Tuple

class JSONSupport(Protocol):
    def supports_json_table(self) -> bool:
        """本方言到底能不能构造 JSON_TABLE。"""
        ...

    def format_json_table_expression(
        self,
        expr,
        dialect_options: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, tuple]:
        """格式化 JSON_TABLE 表达式。

        Args:
            expr: JSONTableExpression 实例
            dialect_options: 后端特定拼写选项，例如：
                - MySQL: {'on_error': 'IGNORE'}
        """
        ...
```

**在表达式中的用法：**

```python
# 后端特定选项属于格式化接口，既不属于能力开关，也不属于表达式本身：
# JSONTableExpression 只接受通用参数
from rhosocial.activerecord.backend.expression.sources.query_sources import (
    JSONTableColumn,
    JSONTableExpression,
)

JSONTableExpression(
    dialect,
    json_column="json_data",
    path='$.addresses[*]',
    columns=[JSONTableColumn("id", "INTEGER", "$.id")],
    alias="addresses",
)
```

**优势：**
- **一个方言一个答案**：开关问几次都是同一个 bool
- **每语句选项只有一处**：格式化接口，其输出恰好是一条语句
- **接口一致**：所有开关形状相同，调用方可以枚举
- **能力不被语句选项污染**：调用方传不同选项，能力答案也不会改变

### 关注格式化函数

混入协议后，请验证相应的格式化函数。例如，如果您混入了 `WindowFunctionMixin`，请检查 Mixin/基类中的 `format_window_specification`；`OVER (...)` 子句本身由所有函数调用共用的 `format_function_call` 组装。

*   如果您的数据库遵循标准 SQL（例如 `OVER (...)`），默认实现即可工作。
*   如果有差异，请覆盖该特定方法。

## RETURNING 子句支持（重要）

保存新记录（INSERT）时，框架需要获取数据库生成的主键值。这是**能力**问题；
方言还发布**策略**，告诉写路径该用哪种机制。完整决策流程与 Mermaid 图见
[DML 写回](dml_returning.md)。

### 主键获取策略

写路径不再按优先级列表挑方法，而是调用
`dialect.suggest_dml_returning(request)`，按返回的
`DMLReturningSuggestion` 执行：

| 机制 | 写路径动作 |
|---|---|
| `RETURNING` / `OUTPUT` / `RETURNING_INTO` | 请求主键列，读取 `result.data` |
| `LAST_INSERT_ID` | 读取 `result.last_insert_id`（仅单列整型键） |
| `FOLLOW_UP` | 没有即时值；需要调用方/自然键做后续读取 |
| `NONE` | 可写，但无法交还新记录 |

下面的能力探针仍决定语句能否带该子句；后端必须同时实现能力与建议。

### 后端实现要求

**如果数据库支持 RETURNING 子句**（如 PostgreSQL、SQLite 3.35+、MariaDB 10.5+
的 INSERT/DELETE）：

`ReturningMixin` 组合三个语句域（`ReturningInsertMixin`、
`ReturningUpdateMixin`、`ReturningDeleteMixin`），通用 `DMLMixin` 继承它。后端
只需为支持的语句覆盖 `supports_returning_*()` 探针（以及可选的通用支持开关）；
对应的 `format_*_returning_clause()` 会按这些探针门控。

```python
from rhosocial.activerecord.backend.dialect.mixins import DMLMixin
from rhosocial.activerecord.backend.dialect.protocols import ReturningSupport

class MyDialect(DMLMixin, ReturningSupport):
    def supports_returning_insert(self) -> bool:
        """根据数据库版本判断 INSERT 是否支持 RETURNING"""
        return self.version >= (x, y, z)  # 替换为实际版本
```

然后与其他建议一起实现插入返回策略：

```python
class MyDMLReturningSuggestionMixin:
    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        if request.object_kind is ObjectKind.VIEW:
            return DMLReturningSuggestion(writable=False, mechanism=ReturningMechanism.NONE, ...)
        if self.supports_returning_insert():
            return DMLReturningSuggestion(
                writable=True,
                mechanism=ReturningMechanism.RETURNING,
                result=ReturningResult.ROW,
                columns=ReturningColumns.ANY,
                value_type=ReturningValueType.ANY,
                scope=ReturningScope.PER_ROW if request.bulk else ReturningScope.SINGLE,
                consistency=ReturningConsistency.NONE,
            )
        ...  # LAST_INSERT_ID / FOLLOW_UP / NONE
```

建议 mixin 组合到方言 bases；普通类即可（runtime-checkable 协议按结构满足，
继承协议会让协议占位 `__init__` 吞掉方言构造函数）。

可选地覆盖通用支持开关（默认均为乐观值）：

| 开关 | 默认值 | 含义 |
|------|--------|------|
| `supports_returning_expressions()` | `True` | 是否允许非列表达式（函数、算术、CASE 等） |
| `supports_returning_alias()` | `True` | 是否允许子句级 `AS alias` |
| `supports_returning_wildcard()` | `True` | 是否允许 `RETURNING *` |
| `supports_returning_single_row()` | `False` | RETURNING 是否天然单行 |
| `supports_returning_old_new()` | `False` | 是否允许 `OLD.<col>` / `NEW.<col>` 引用 |
| `supports_returning_into()` | `False` | 是否允许 `RETURNING ... INTO` / `OUTPUT ... INTO` |

**如果数据库不支持 RETURNING 子句**：

- 仅当主键是单列、整型、数据库生成时，建议才返回 `LAST_INSERT_ID`
  （`cursor.lastrowid` / `last_insert_id`）。
- 有自然键或调用方提供的键时，`FOLLOW_UP` 可以承诺后续读取；它必须携带
  `FollowUpReadPlan`（时机、键来源、列、scope、一致性），ActiveRecord 用查询
  构建器执行 SELECT。
- UPDATE 的 follow-up 在写后读取；DELETE 在写前读取，没有键或无法预读时返回
  `NONE`。
- `delete(keep_snapshot=True)` 与 `bulk_delete(records, keep_snapshot=True)` 使用
  普通预读 SELECT 读取全部映射列，不要求 DELETE 语句本身支持 `RETURNING`。
- 否则返回 `NONE`：行可写，但生成键读不回来；不要让键静默为 `NULL`。

### 兼容性矩阵

| 数据库 | RETURNING 支持 | 读回说明 |
|--------|---------------|----------|
| SQLite | 3.35.0+ | 否则 `lastrowid`（仅单列整型键） |
| PostgreSQL | 8.2+ | `RETURNING`；`SERIAL` 家族由序列支撑 |
| MySQL | 不支持 | 仅 `last_insert_id`（单列整型键） |
| MariaDB | INSERT/DELETE 10.5+；UPDATE 13.0+ | `RETURNING` 或 `last_insert_id` |
| SQL Server | `OUTPUT`（不是 RETURNING） | OUTPUT 结果集；无 `last_insert_id` |
| Oracle | `RETURNING INTO` | 逐行输出绑定；无 `last_insert_id` |
| Firebird | 3.0+ `RETURNING` | 结果集，不是 INTO；批量逐行读回（后端循环） |
| Snowflake | 无 DML RETURNING | 只能按 key 回查；生成 identity 不可读 |
| ClickHouse | 不支持 | 后端生成整型键，经 `last_insert_id` |
| BigQuery | 不支持 | 后端生成整型键，经 `last_insert_id` |

> bool:
        """根据数据库版本判断 INSERT 是否支持 RETURNING"""
        return self.version >= (x, y, z)  # 替换为实际版本号
```

可选地覆盖以下通用支持开关以反映方言限制（默认均为乐观值）：

| 开关 | 默认值 | 含义 |
|------|--------|------|
| `supports_returning_expressions()` | `True` | 是否允许非列表达式（函数、算术、CASE 等） |
| `supports_returning_alias()` | `True` | 是否允许子句级别 `AS alias` |
| `supports_returning_wildcard()` | `True` | 是否允许 `RETURNING *` |
| `supports_returning_single_row()` | `False` | RETURNING 是否天然单行 |
| `supports_returning_old_new()` | `False` | 是否允许 `OLD.<col>` / `NEW.<col>` 引用 |
| `supports_returning_into()` | `False` | 是否允许 `RETURNING ... INTO` / `OUTPUT ... INTO` |

**如果数据库不支持 RETURNING 子句**：

- 必须确保 `cursor.lastrowid` 可用（大多数 Python 数据库驱动都支持）
- 仅支持整型自增主键（`IntegerPKMixin`）
- 不支持 RETURNING 的后端，使用非整型主键（如 UUID）的新记录保存会失败

### 兼容性矩阵

| 数据库 | RETURNING 支持 | 最低版本 |
|--------|---------------|----------|
| SQLite | ✅ | 3.35.0 |
| PostgreSQL | ✅ | 所有版本 |
| MySQL | ❌ | - (使用 last_insert_id) |
| MariaDB | ❌ | - (使用 last_insert_id) |

> 💡 **AI提示词示例**: "如何在自定义后端中实现 RETURNING 子句支持？如果不支持 RETURNING，有什么限制？"

## 测试与协议支持

Rhosocial ActiveRecord 的测试套件被设计为能够感知协议。这意味着它会自动适应您的后端能力：

*   **自动测试选择**: 测试运行器会检查您方言的特性标志（例如 `supports_window_functions()`）。
*   **跳过不支持的特性**: 如果您的方言对特定特性返回 `False`，相应的测试将被自动跳过。
*   **验证**: 如果您的方言返回 `True` 但未能为该特性生成有效的 SQL，测试将会失败。

因此，准确实现方言中的 `supports_*` 方法至关重要。切勿对您尚未完全实现或验证的特性返回 `True`。

## 约束能力检测

rhosocial-activerecord 提供了 `ConstraintSupport` 协议，用于检测数据库对 SQL 标准约束功能的支持能力。

### 支持的约束类型

| 类别 | 特性 | SQL 标准 |
|------|------|----------|
| 基础约束 | PRIMARY KEY, UNIQUE, NOT NULL, CHECK, FOREIGN KEY | SQL-86/SQL-92 |
| 外键动作 | ON DELETE, ON UPDATE | SQL-92 |
| 匹配模式 | MATCH {SIMPLE\|PARTIAL\|FULL} | SQL:1999 |
| 延迟约束 | DEFERRABLE / INITIALLY DEFERRED/IMMEDIATE | SQL:1999 |
| 约束控制 | ENFORCED / NOT ENFORCED | SQL:2016 |
| ALTER TABLE | ADD CONSTRAINT, DROP CONSTRAINT | SQL-92 |

### 实现示例

```python
from rhosocial.activerecord.backend.dialect.mixins import ConstraintMixin
from rhosocial.activerecord.backend.dialect.protocols import ConstraintSupport

class MyDialect(ConstraintMixin, ConstraintSupport):
    def supports_check_constraint(self) -> bool:
        """根据数据库版本判断是否支持 CHECK 约束"""
        return self.version >= (8, 0, 0)

    def supports_fk_match(self) -> bool:
        """SQLite 不支持 MATCH 子句"""
        return False
```

### 使用示例

```python
if dialect.supports_check_constraint():
    # 可以使用 CHECK 约束
    pass

if dialect.supports_add_constraint():
    # 可以使用 ALTER TABLE ADD CONSTRAINT
    pass
```

### SQLite 特殊说明

SQLite 不支持 `ALTER TABLE ADD/DROP CONSTRAINT`，也不支持 `MATCH` 子句、`DEFERRABLE` 表约束和 `ENFORCED/NOT ENFORCED` 控制。在实现 SQLite 方言时，这些方法应返回 `False`。

> 💡 **AI提示词示例**: "如何在自定义后端中实现约束能力检测？不同数据库对约束的支持有哪些差异？"

## 后端命令行 (CLI) 支持

后端还可以通过实现 `__main__.py` 模块作为命令行工具使用。这对于调试、快速访问数据库或测试您的实现非常有用。

例如，**SQLite** 后端 (`src/rhosocial/activerecord/backend/impl/sqlite/__main__.py`) 可以直接执行：

```bash
# 针对数据库文件运行 SQL 查询
python -m rhosocial.activerecord.backend.impl.sqlite --db-file my.db "SELECT * FROM users"

# 执行 SQL 脚本文件
python -m rhosocial.activerecord.backend.impl.sqlite --db-file my.db -f schema.sql --executescript
```

## 后端特定表达式与协议

在实现数据库后端时，您可能需要添加对非 SQL 标准特性的支持。本节介绍添加新表达式及其对应协议的流程。

### 表达式与协议的关系

rhosocial-activerecord 中的表达式分为两类：

1. **通用表达式 (Generic Expressions)**：定义在 `src/rhosocial/activerecord/backend/expression/`，可在所有数据库中使用，基于标准 SQL 或方言抽象。

2. **后端特定表达式 (Backend-Specific Expressions)**：定义在后端特定的 `expression/` 子目录（如 `mysql/expression/`），实现特定数据库的功能。

### 协议-表达式-格式化模式

每个后端特定特性通常遵循以下模式：

```
协议 (supports_* + format_*) 
    ↓
表达式 (收集参数，调用 dialect.format_*)
    ↓
Dialect 格式化实现
```

#### 示例：MySQL MATCH...AGAINST

**步骤 1: 定义协议** (`mysql/protocols.py`，Protocol: 协议)

```python
from typing import Protocol, Tuple, runtime_checkable


@runtime_checkable
class FullTextSearchSupport(Protocol):
    def supports_fulltext_index(self) -> bool:  # supports_* 方法
        """是否支持 FULLTEXT 索引"""
        ...

    def format_match_against(  # format_* 方法
        self,
        expr: "MatchAgainstExpression",
    ) -> Tuple[str, tuple]:
        """格式化 MATCH...AGAINST 表达式"""
        ...
```

**步骤 2: 定义表达式** (`mysql/expression/match_against.py`，Expression: 表达式)

```python
from typing import List, Optional

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.expression import AliasableMixin, SQLValue
from rhosocial.activerecord.backend.expression.bases.mixins import ComparisonMixin


class MatchAgainstExpression(AliasableMixin, ComparisonMixin, SQLValue):
    def __init__(
        self,
        dialect: SQLDialectBase,
        columns: List[str],
        search_string: str,
        mode: Optional[str] = None,
    ):
        super().__init__(dialect)
        self.columns = columns
        self.search_string = search_string
        self.mode = mode

    @property
    def format_method(self) -> str:
        # 绝不复写 to_sql()：BaseExpression.to_sql() 会在绑定的方言上
        # 解析该名称并调用 dialect.format_match_against(expr)。
        return "format_match_against"
```

**步骤 3: 在方言中实现协议** (`mysql/dialect.py`，Dialect: 方言)

```python
from typing import Protocol, Tuple, runtime_checkable

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


@runtime_checkable
class FullTextSearchSupport(Protocol):
    def supports_fulltext_index(self) -> bool: ...

    def format_match_against(self, expr: "MatchAgainstExpression") -> Tuple[str, tuple]: ...


class MySQLDialect(
    SQLDialectBase,
    FullTextSearchSupport,  # 添加协议
):
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

    def format_match_against(
        self,
        expr: MatchAgainstExpression,
    ) -> Tuple[str, tuple]:
        cols_sql = ", ".join(self.format_identifier(c) for c in expr.columns)
        placeholder = self.get_parameter_placeholder()

        # 模式映射 (mode mapping)
        mode_map = {
            "NATURAL_LANGUAGE": "IN NATURAL LANGUAGE MODE",
            "BOOLEAN": "IN BOOLEAN MODE",
            "QUERY_EXPANSION": "IN NATURAL LANGUAGE MODE WITH QUERY EXPANSION",
        }
        mode_str = mode_map.get(expr.mode, "IN NATURAL LANGUAGE MODE")

        sql = f"MATCH({cols_sql}) AGAINST({placeholder} {mode_str})"
        return sql, (expr.search_string,)
```

**步骤 4: 添加测试**

```python
def test_match_against_expression(self):
    dialect = MySQLDialect()
    dialect.version = (8, 0, 0)
    expr = MatchAgainstExpression(
        dialect,
        columns=['title', 'content'],
        search_string='database',
    )
    sql, params = expr.to_sql()
    assert 'MATCH' in sql
    assert 'AGAINST' in sql
    assert params == ('database',)
```

### 使用此模式的场景

在以下情况下使用此模式：

1. 特性是后端特定的（非 SQL 标准）
2. 特性需要版本检测
3. 需要多种格式化函数（如创建索引 + 查询）
4. 表达式需要与查询构建器集成

### 将协议实现分离到 Mixin

为了更好的组织，协议实现可以分离到单独的 mixin 类中，避免方言类过于臃肿。这正是 MySQL 使用的模式：

**`mysql/mixins.py`** (协议实现)

```python
from typing import Tuple


class MySQLFullTextMixin:
    def supports_fulltext_index(self) -> bool:
        return self.version_at_least((5, 6, 0))

    def supports_fulltext_parser(self) -> bool:
        return self.version_at_least((5, 1, 0))

    def format_match_against(
        self,
        expr: MatchAgainstExpression,
    ) -> Tuple[str, tuple]:
        # 实现...
        return "", ()
```

**`mysql/dialect.py`** (组合 Mixin)

```python
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


class MySQLDialect(
    SQLDialectBase,
    MySQLFullTextMixin,  # 分离的 mixin 用于组织
    FullTextSearchSupport,
):
    pass
```

优势：
- **代码组织**：相关方法分组在一起
- **可维护性**：更容易定位和修改特定特性
- **可重用性**：可以根据需要混合到不同的方言中

### 协议方法说明

| 方法类型 | 用途 |
|----------|------|
| `supports_*` | 检查特性是否支持（基于版本） |
| `format_*` | 生成特性的 SQL |
| `format_create_*` | 生成 CREATE 语句（如适用） |

### 强制流程：新增方言方法必须经过 Protocol → Mixin → Dialect

**严禁直接在方言类中添加 `format_*` 或 `supports_*` 方法。** 每个新的方言方法必须按以下三步流程完成：

1. **Protocol**：在对应的 Protocol 类中声明接口签名（`supports_*` + `format_*`）
2. **Mixin**：在对应的 Mixin 类中提供默认实现（不支持的抛 `UnsupportedFeatureError`，`supports_*` 默认返回 `False`）
3. **Dialect**：在具体方言类中混入 Protocol + Mixin，覆盖需要的方法

**原因**：探查工具（`devtools/inspect`）依赖 Protocol 和 Mixin 来发现能力声明和方法签名。跳过任何一步会导致探查工具遗漏该方法，使得后端能力无法被正确检测。

**通用 vs 后端特定**：
- **通用特性**（SQL 标准或多数数据库支持）：Protocol 和 Mixin 定义在核心包 `dialect/protocols.py` 和 `dialect/mixins.py` 中
- **后端特定特性**（仅某个数据库支持）：Protocol 和 Mixin 定义在后端包自己的 `protocols.py` 和 `mixins.py` 中，但命名必须带后端前缀（如 `MySQLModifyColumnSupport`、`MySQLModifyColumnMixin`）

**示例**：为 MySQL 添加 `MODIFY COLUMN` 支持

```python
from typing import Protocol, Tuple, runtime_checkable


# 步骤 1: MySQL 专属 Protocol (mysql/protocols.py)
@runtime_checkable
class MySQLModifyColumnSupport(Protocol):
    def supports_modify_column(self) -> bool: ...
    def format_modify_column_action(self, action) -> Tuple[str, tuple]: ...


# 步骤 2: MySQL 专属 Mixin (mysql/mixins.py)
class MySQLModifyColumnMixin:
    def supports_modify_column(self) -> bool:
        return self.version_at_least((5, 0, 0))  # 所有 MySQL 5.x+ 支持

    def format_modify_column_action(self, action) -> Tuple[str, tuple]:
        col_sql, col_params = self.format_column_definition(action.column)
        sql = f"MODIFY COLUMN {col_sql}"
        if action.after_column:
            sql += f" AFTER {self.format_identifier(action.after_column)}"
        elif action.first:
            sql += " FIRST"
        return sql, col_params


# 步骤 3: MySQL 方言混入 Protocol + Mixin (mysql/dialect.py)
from rhosocial.activerecord.backend.dialect.base import SQLDialectBase


class MySQLDialect(
    SQLDialectBase,
    MySQLModifyColumnMixin,
    MySQLModifyColumnSupport,
):
    pass  # Mixin 中已有实现，无需额外覆盖
```

> **注意**：核心包的 `SQLDialectBase`（`base.py`）中可以提供抛 `UnsupportedFeatureError` 的默认实现，确保 `AlterTableAction.to_sql()` 等调用路径不会因方法缺失而崩溃。但这**不替代** Protocol/Mixin 步骤——默认实现只是安全兜底，真正的接口声明和能力检测仍需通过 Protocol/Mixin 完成。
