# 后端架构

后端是 `rhosocial-activerecord` 的最底层，是与数据库真正打交道的组件。它被刻意拆分为两个相互独立的部分：

- **`Backend`（后端）**——持有连接、执行 SQL、管理事务与类型适配器。它只知道「**如何运行**」SQL，却不知道「**如何构建**」SQL。
- **`Dialect`（方言）**——持有某个具体数据库的 SQL 语法，负责把表达式对象渲染成 SQL 字符串与参数元组。它只知道「**如何构建**」SQL，却不触碰任何连接。

**表达式—方言**这一对是整个设计的精髓：表达式只*描述*结构并收集参数；方言是把这份描述翻译成具体数据库 SQL 的**唯一**出口。

## 后端的两个半边

```mermaid
flowchart TB
    subgraph AR["ActiveRecord 层"]
        Model["ActiveRecord 模型"]
        Query["ActiveQuery / FieldProxy"]
    end

    subgraph BE["后端组件 (Backend)"]
        B["StorageBackend"]
        B --- BC["ConnectionMixin"]
        B --- BE1["ExecutionMixin"]
        B --- BT["TransactionManagementMixin"]
        B --- BA["TypeAdaptionMixin"]
        B --- BO["SQLOperationsMixin<br/>ResultProcessingMixin<br/>BatchExecutionMixin<br/>ExecutionHooksMixin<br/>SQLBuildingMixin<br/>ReturningClauseMixin<br/>LoggingMixin"]
    end

    subgraph DI["方言组件 (Dialect)"]
        D["SQLDialect"]
        D --- DM["约 40 个通用 Mixin<br/>(CTE、Window、JSON、<br/>DDL table/index/type、<br/>predicate、join、…)"]
        D --- DS["约 16 个 SQLite 专属 Mixin<br/>(Pragma、FTS5、RTree、<br/>Identifier、Introspection、…)"]
    end

    subgraph EX["表达式系统"]
        E["表达式 AST<br/>(Column / Parameter / Comparison / …)"]
    end

    Model --> Query
    Query --> E
    E -->|"to_sql() 委托给 format_*()"| D
    DI -.->|"渲染出 SQL + 参数（不碰连接）"| E
    E -->|"交出 SQL + 参数"| B
    BE -.->|"连接 / 执行 / 管理事务"| DB[("数据库驱动 (DB-API)")]
    D -.->|"能力协议 (supports_*)"| B
```

## 职责边界

| 关注点 | `Backend` | `Dialect` | `Expression` |
|--------|-----------|-----------|--------------|
| 持有连接 / 游标 | ✅ | ❌ | ❌ |
| 执行 SQL、取回行 | ✅ | ❌ | ❌ |
| 管理事务（begin/commit/rollback/savepoint） | ✅ | ❌ | ❌ |
| Python ↔ DBAPI 类型映射（适配器） | ✅ | ❌ | ❌ |
| 渲染 SQL 与参数占位符 | ❌ | ✅ | ❌ |
| 标识符引用、字面量转义 | ❌ | ✅ | ❌ |
| 声明能力支持（`supports_*`） | ✅（后端协议） | ✅（方言协议） | ❌ |
| 描述查询结构、收集参数 | ❌ | ❌ | ✅ |

后端明确地**不**继承方言，方言也**不**持有后端引用。二者只通过「方言产出、后端消费」的
`SQL 字符串 + 参数元组`协作——因此同一份表达式可在所有后端上原样渲染并执行。

## 后端组成（`StorageBackend`）

同步后端纯粹通过把多个 Mixin 组合到一个最小基类上而组装：

```mermaid
classDiagram
    class StorageBackendBase {
        <<abstract>>
        +config
        +_connection
        +_transaction_level
        +adapter_registry
        +connect()*
        +disconnect()*
        +ping()*
        +_handle_error()*
        +get_server_version()*
        +introspect_and_adapt()*
    }
    class LoggingMixin
    class TypeAdaptionMixin
    class SQLBuildingMixin
    class ReturningClauseMixin
    class ResultProcessingMixin
    class SQLOperationsMixin
    class ExecutionMixin
    class BatchExecutionMixin
    class ExecutionHooksMixin
    class ConnectionMixin
    class TransactionManagementMixin

    StorageBackendBase <|-- StorageBackend
    LoggingMixin <|-- StorageBackend
    TypeAdaptionMixin <|-- StorageBackend
    SQLBuildingMixin <|-- StorageBackend
    ReturningClauseMixin <|-- StorageBackend
    ResultProcessingMixin <|-- StorageBackend
    SQLOperationsMixin <|-- StorageBackend
    ExecutionMixin <|-- StorageBackend
    BatchExecutionMixin <|-- StorageBackend
    ExecutionHooksMixin <|-- StorageBackend
    ConnectionMixin <|-- StorageBackend
    TransactionManagementMixin <|-- StorageBackend
```

`AsyncStorageBackend` 完全镜像这一结构，只是把每个 Mixin 换成对应的异步版本
（如 `ExecutionMixin` → `AsyncExecutionMixin`），从而保持完整的同步 / 异步 API 对等。

## 方言组成（`SQLDialect`）

方言是另一面镜子——由数量多得多的「格式化 Mixin」组装而成：

```mermaid
classDiagram
    class SQLDialectBase {
        <<abstract>>
        +name
        +version
        +get_parameter_placeholder()
        +inline_sql_literal()
        +get_isolation_level_name()
        +supports_*()
        +validate_*()
    }
    class Generic_Mixins["约 40 个通用 Mixin<br/>(validate_* + format_* 方法)"]
    class BackendSpecific_Mixins["约 16 个 SQLite* Mixin<br/>(SQLite 专属 validate_* + format_*)"]

    SQLDialectBase <|-- SQLiteDialect
    Generic_Mixins <|-- SQLiteDialect
    BackendSpecific_Mixins <|-- SQLiteDialect
```

- **通用 Mixin** 一次性覆盖 SQL 标准语义（CTE、窗口函数、JSON、锁、upsert、用于
  table/index/view/type/sequence 的 DDL、谓词、联结、集合运算、分组……），所有后端开箱即得。
- **后端专属 Mixin** 增加只有该数据库才理解的能力，且一律以前端名字命名
  （`SQLitePragmaMixin`、`SQLiteFTS5Mixin`……），因此不同后端之间永不相撞。

哪一层为某问题作答，有两条规则，动手新增 mixin 之前值得先知道：

- **域住在以自己命名的模块里。** 成员所属的能力组由**声明类所在的模块**推导，于是
  `mixins/cte.py` 答 `generic:cte`，`impl.sqlite.mixins.explain` 答 `sqlite:explain`。
  把类搬个模块，组名随之改变。
- **答案属于提问所指的那个域。** 声明在方言类自身上的成员会归到 `sqlite:dialect`
  —— 即组合骨架；而声明在非能力域基类上的成员会**整条从解析面消失**，尽管调用时答案正确。

完整模型——有选择地组合、四种来由状态、以及怎样询问一个方言它答什么——见
**[通用层与具体层](capability-surface.md)**。

## 数据流：从表达式到结果

```mermaid
sequenceDiagram
    participant M as 模型 / 查询
    participant E as 表达式 AST
    participant D as Dialect
    participant B as Backend
    participant DB as 数据库

    M->>E: 构建查询（Column、Parameter、Comparison、…）
    E->>D: to_sql() → dialect.format_*(self)
    D-->>E: (SQL 字符串, 参数元组)
    E->>B: 交出 SQL + 参数
    B->>DB: 打开连接、执行、取回行
    DB-->>B: 原始行
    B-->>M: 映射后的结果（经由类型适配器）
```

两条规则让这一切既安全又可预测：

1. **表达式绝不自行拼接 SQL 字符串。** 它只描述结构并收集参数；每个值都经由参数占位符
   （`?`）绑定，遵循 DB-API 2.0（PEP 249）要求的「SQL 与参数分离」。
2. **方言是唯一的渲染出口。** 任何表达式都可调用 `to_sql()` 检视它将要产出的确切 SQL，
   因为所有渲染都汇聚到方言的 `format_*` 方法。

## 能力协商

后端与方言都不靠继承深度来声明能力，而是在两个层面暴露细粒度的协议：

- `backend/protocols.py` —— 后端级声明（`ConcurrencyAware`……）
- `dialect/protocols.py` —— 方言级声明（`WindowFunctionSupport`、`JSONSupport`、
  `DataTypeSupport`、`UserDefinedTypeSupport`、`DomainSupport`……）

这些协议都是运行时可检测的（`runtime_checkable`），`supports_*` 方法按**实际连接到的服务器版本**
门控行为。后端在连接后会通过 `introspect_and_adapt()` 重新适配方言，因此能力是「与服务器
协商的」，而非静态声明。

在适配**之前**询问能力，过去的行为不同：它会抛 `DialectNotAdaptedException`，于是每个只想
知道「有没有这个特性」的调用者都得去捕获它。现在的版本词汇表会先给出答案：

| 访问方式 | 回答的问题 |
|---------|-----------|
| `dialect._declared_version()` | dialect 无需询问服务器就能给出的版本（SQLite 用的是所链接引擎的版本），或 `None` |
| `dialect.version_or_none` | 已适配的版本，否则是声明的版本，否则 `None` —— 从不抛异常 |
| `dialect.version_at_least(v)` | 当前生效版本是否不低于 `v`；未知时返回 `False` |
| `backend.get_cached_server_version()` | 后端已解析出的版本，无需再往返一次 —— 尚未解析时为 `None` |
| `introspector.server_version` | 内省器从服务器读到的版本 |

因此版本未知时 `supports_*()` 报告「不支持」，而严格的 `dialect.version` 仍然抛异常：
渲染器要决定**发出哪种** SQL，就必须知道它所门控的版本；在这里猜测只会生成服务器会拒绝的 SQL。

## 参见

- **[自定义后端](custom_backend.md)** —— 如何用同样这些 Mixin 与协议组装你自己的后端
- **[表达式系统](expression/README.md)** —— 表达式一侧的实现细节
- **[架构设计](../introduction/architecture.md)** —— 位于后端之上的 ActiveRecord / 查询总体架构