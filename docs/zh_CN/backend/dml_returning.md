# DML 写回：RETURNING、标识与紧跟调用

一次 `INSERT` 实际包含两个不同问题：

1. **声明**：数据库生成列在 DDL 里如何声明？
2. **读回**：写语句如何把新记录或新标识交还调用方？

前者由 `suggest_generated_value(default_type)` 回答，后者由
`suggest_dml_returning(request)` 回答。两者都是方言上的建议（策略值），不是能力
开关；`supports_returning_*` 只回答“这条语句能不能带该子句”。

## 三个层次

| 层 | 回答的问题 | 位置 |
|---|---|---|
| 能力 | 语句能否带 `RETURNING` / `OUTPUT` / `RETURNING INTO` | `supports_returning_insert/update/delete` 及其子句形状探针 |
| DDL 建议 | 数据库生成列如何声明 | `suggest_generated_value` |
| DML 建议 | INSERT 如何交还新行/标识 | `suggest_dml_returning` |

能力回答语法，建议回答策略，两者不能互相冒充。例如 Snowflake 既不能写
`RETURNING`，也不该因为版本探针而假装能写。

## 单行插入（新记录的 `save()`）

```mermaid
flowchart TD
    A["新记录 save()"] --> B["构造 DMLReturningRequest"]
    B --> C{"object_kind"}
    C -->|"VIEW"| R["拒绝：对象不可写"]
    C -->|"TABLE"| D["dialect.suggest_dml_returning(request)"]
    D --> E{"writable?"}
    E -->|"否"| R
    E -->|"是"| F{"mechanism"}
    F -->|"RETURNING / OUTPUT / RETURNING_INTO"| G["请求主键列；读取 result.data"]
    F -->|"LAST_INSERT_ID"| H["读取 result.last_insert_id"]
    F -->|"FOLLOW_UP"| I["执行结构化紧跟回查（时机 + 键 + 一致性）"]
    F -->|"NONE"| J{"调用方是否提供了主键？"}
    J -->|"是"| K["保留调用方提供的键"]
    J -->|"否"| L["明确报错或保持键未设置"]
```

各分支含义：

- **视图**：建议返回 `writable=False`，写路径在发出 SQL 前拒绝。映射视图的模型
  声明 `__object_kind__ = ObjectKind.VIEW`。
- **即时 returning**：`RETURNING`、SQL Server `OUTPUT` 或 Oracle
  `RETURNING INTO`。写路径向后台请求主键列，并从 `QueryResult.data` 读取返回行。
- **last insert id**：单列、整型、数据库生成的主键可通过
  `QueryResult.last_insert_id` 读取（MySQL、旧 MariaDB、3.35 之前的 SQLite，
  以及 ClickHouse/BigQuery 的后端生成整型键）。其他主键形状不适用。
- **紧跟调用（follow-up）**：引擎不随写语句返回行。这时建议必须给出
  `FollowUpReadPlan`：时机、识别键、列范围、批量 scope 与事务要求。ActiveRecord
  用自己的查询构建器执行该配方；方言永远不返回 SQL 文本。没有可用键时返回
  `NONE`，而不是给出无法执行的承诺。
- **无机制**：表可写，但没有任何办法交还新记录。数据库生成的键无法读取时会明确
  报告，而不是静默留 `NULL`。

## 更新与删除

```mermaid
flowchart TD
    A["update() / delete()"] --> B["构造 operation = UPDATE / DELETE 的 request"]
    B --> C["dialect.suggest_dml_returning(request)"]
    C --> D{"mechanism"}
    D -->|"RETURNING / OUTPUT / RETURNING_INTO"| E["请求 returning 列；消费 result.data"]
    D -->|"FOLLOW_UP（UPDATE）"| F["写后按当前键或写谓词回查"]
    D -->|"FOLLOW_UP（DELETE）"| G["删除前读取；删除后该行已不存在"]
    D -->|"NONE"| H["只读取 affected_rows"]
```

操作类型决定回查时机：

- **UPDATE** 使用 `AFTER_WRITE`：行仍存在，回查用存储值刷新实例（包括触发器/
  默认值带来的变化）。
- **DELETE** 使用 `BEFORE_WRITE`：删除后 SELECT 再也找不到该行。建议不会为
  DELETE 提供写后回查；没有 `RETURNING`/`OUTPUT` 的后端要么提供删除前读取，
  要么回答 `NONE`。
- 即时 returning 机制随语句返回行，UPDATE/DELETE 可以直接消费 `result.data`，
  不需要第二次查询。

## 紧跟回查配方

`FOLLOW_UP` 不是空头承诺。`DMLReturningSuggestion.follow_up` 携带一个 frozen
`FollowUpReadPlan`：

| 字段 | 含义 |
|---|---|
| `timing` | INSERT/UPDATE 为 `AFTER_WRITE`；DELETE 为 `BEFORE_WRITE` |
| `key_source` | `PRIMARY_KEY`、`NATURAL_KEY` 或 `WRITE_PREDICATE` |
| `columns` | 需要读取的列（`ANY` 或 `PRIMARY_KEY_ONLY`） |
| `scope` | 单行；批量对每行重复同一配方 |
| `consistency` | `SAME_TRANSACTION`、`SAME_SESSION` 或 `NONE` |

配方刻意不是表达式：建议层没有表名、键值和 SQL 渲染器。ActiveRecord 从模型
自己的声明解析键，并用查询构建器生成 SELECT。构造 `FOLLOW_UP` 建议时缺少
配方会直接拒绝；非 follow-up 建议也不能携带配方。

## 删除快照

`delete(keep_snapshot=True)` 与 `bulk_delete(records, keep_snapshot=True)` 在删除
成功后把 frozen `DeletedRecordSnapshot` 保存在实例上。默认 `False` 不改变原有
返回值与写路径。

- 写前用查询构建器读取完整映射行；后端有事务时，读取与写入放在同一事务；
- 快照包含全部映射列（普通列、identity、生成/计算列）；关系字段与派生字段不是
  表列，不进入快照；
- 全有或全无：任一映射列读不到就抛 `UnsupportedFeatureError`，不删除、不产生
  部分快照；
- 只有 `affected_rows > 0` 才设置快照；行不存在或删除失败时
  `deleted_snapshot = None`；
- `DeletedRecordSnapshot` 为 frozen：`model_name`、`primary_key`、`fields`
  （只读映射）、`deleted_at`（UTC，微秒精度）；
- 批量删除为每个 record 保存各自快照，整批共享同一 `deleted_at`；部分成功时
  不给未确认的 record 设置快照；
- 后续成功 `save()` 会清空实例上的引用；如果调用方已持有 frozen 值，它仍然有效。

## 批量 `bulk_create()`

```mermaid
flowchart TD
    A["bulk_create(records)"] --> B["构造 bulk = true 的 request"]
    B --> C["dialect.suggest_dml_returning(request)"]
    C --> D{"scope"}
    D -->|"PER_ROW"| E["请求 returning 列；逐行回填"]
    D -->|"FIRST_OF_BATCH"| F["读取 last_insert_id；仅在模型接受连续 ID 时按 first + j 回填"]
    D -->|"SINGLE"| G["没有逐行回填；退回逐条插入或拒绝"]
    D -->|"NONE"| H["不回填；使用调用方键或保持未设置"]
```

`scope` 是批量契约：

- **`PER_ROW`**：机制对每个受影响行返回一行。覆盖 `RETURNING`、SQL Server
  `OUTPUT`，以及 Oracle 后端逐行执行 `RETURNING INTO` 的循环。
- **`FIRST_OF_BATCH`**：只能可靠拿到批量的第一个生成标识。`last_insert_id + j`
  属于这里；它是对连续 ID 的假设，不是通用保证。
- **`SINGLE`**：机制只对单行定义，不能假装一行返回值代表整批。
- **`NONE`**：没有逐行回填。

建议携带 follow-up 配方时，`bulk_create` 会对每个主键仍未设置的记录执行同一
配方。批量本身已在一个事务中运行，因此 `SAME_TRANSACTION` 无需再开事务。

## 后端矩阵

| 后端 | DDL 生成值 | 单行插入读回 | 批量 scope |
|---|---|---|---|
| SQLite | `INTEGER PRIMARY KEY AUTOINCREMENT` | `RETURNING`（3.35+）或 `lastrowid` | 3.35+ `PER_ROW`；更早 `FIRST_OF_BATCH` |
| MySQL | `AUTO_INCREMENT` | `last_insert_id`（仅单列整型键） | `FIRST_OF_BATCH` |
| MariaDB | `AUTO_INCREMENT` | `RETURNING`（10.5+ INSERT/DELETE）或 `last_insert_id` | RETURNING 时 `PER_ROW`；否则 `FIRST_OF_BATCH` |
| PostgreSQL | `SERIAL` / `BIGSERIAL`（序列支撑） | `RETURNING` | `PER_ROW` |
| SQL Server | `IDENTITY` | `OUTPUT` | `PER_ROW` |
| Oracle | `IDENTITY` | `RETURNING INTO` | `PER_ROW`（后端逐行循环） |
| Firebird | `IDENTITY` | `RETURNING` | `PER_ROW`（后端逐行循环） |
| Snowflake | `IDENTITY` | 无 DML 读回；有键时紧跟回查 | `SINGLE`（follow-up）或 `NONE` |
| ClickHouse | 普通整型列中的客户端 snowflake id | 后端生成 id，经 `last_insert_id` | `FIRST_OF_BATCH` |
| BigQuery | 客户端/嵌入式整型键 | 后端生成 id，经 `last_insert_id` | `FIRST_OF_BATCH` |
| Dummy | 无（测试替身） | 取决于组合的方言能力 | 遵循同一计划 |

Snowflake 是重要例外：它可以声明 `IDENTITY` 列，但没有 DML `RETURNING`；
`LAST_QUERY_ID()` + `RESULT_SCAN` 只暴露插入行数。因此 DDL 建议与 DML 建议
不必承诺同一件事：Snowflake 的生成键在没有自然键/调用方键时，可写但不可读回。

## 标识、序列与自增

`suggest_generated_value` 返回 `GeneratedValueSuggestion`，其 `state` 为：

| 状态 | 含义 | 示例 |
|---|---|---|
| `generate` | 在列上追加子句 | `AUTO_INCREMENT`、`AUTOINCREMENT`、`IDENTITY` |
| `embedded-in-type` | 机制由存储类型承载 | PostgreSQL `SERIAL`；ClickHouse/BigQuery 普通整型 |
| `unsupported` | 后端没有该机制 | 不支持引擎上显式声明的 identity |
| `no-action` | 这不是生成键 | dummy 测试替身 |

DDL 层通过统一的 `GeneratedKeySuggestion`（`suggest_generated_key`）给出生成键答案；
尚未迁移的后端仍使用兼容值 `GeneratedValueSuggestion`（`suggest_generated_value`）。
sequence、内联 identity 与 auto-increment 是机制/动作，而不是三个独立的建议。统一
答案允许调用方声明偏好（默认 `ANY`）并请求选项（`generation`、`start`、`increment`、
范围、`cycle`）；方言无法表达的偏好会以 `UNSUPPORTED` 加 `alternatives` 报告，绝不
静默替换。参见[后端建议](suggestions.md#生成键问题)。DML 侧消费它们确立的
*事实*——值是否由数据库生成——并据此选择读回路线：

| DDL 声明 | DDL 建议 | 典型单行 DML 答案 |
|---|---|---|
| MySQL/MariaDB `AUTO_INCREMENT` | `generate` + 自增子句 | `LAST_INSERT_ID`（单列整型键）；MariaDB 10.5+ 为 `RETURNING` |
| SQLite `INTEGER PRIMARY KEY AUTOINCREMENT` | `generate` + SQLite 子句 | `RETURNING`（3.35+），否则 `LAST_INSERT_ID`（`lastrowid`） |
| PostgreSQL `SERIAL` / `BIGSERIAL`（序列支撑） | `embedded-in-type` | `RETURNING` |
| SQL Server / Oracle / Firebird / Snowflake `IDENTITY` | `generate` + `IdentityClause` | `OUTPUT` / `RETURNING INTO` / `RETURNING`；Snowflake 为 `FOLLOW_UP` 或 `NONE` |
| ClickHouse / BigQuery 由后端填充的普通整型列 | `embedded-in-type` | `LAST_INSERT_ID`（后端生成 id） |
| 显式 `CREATE SEQUENCE` + `NEXTVAL` 默认值 | 后端采用新协议时，`suggest_generated_key` 以 `SEQUENCE` 加计划作答；兼容值没有对应的独立状态 | `RETURNING` / `RETURNING INTO`；调用方预取 `seq.NEXTVAL` 是替代方案 |
| 无生成值（UUID、调用方键、测试替身） | `no-action` / `unsupported` | 不需要读回；`caller_key=True` 或 `NONE` |

声明与读回在 INSERT 处汇合：

- `generate` / `embedded-in-type` 表示由数据库（或后端代其）提供值；DML 建议在
  即时机制、标量 `last_insert_id`、紧跟回查或 `NONE` 中选择。
- 序列支撑的默认值（PostgreSQL `SERIAL`、Oracle/Firebird 序列）可通过
  `RETURNING` / `RETURNING INTO` 返回；预先取 `seq.NEXTVAL` 是调用方的替代方案。
- 客户端生成的 UUID 在插入前已知；DML 建议不需要返回它，`caller_key` 为真。
- `unsupported` / `no-action` 表示没有生成值；DML 建议不得声称有标识机制。

## 失败模式

- **视图**：`writable=False`，写入被拒绝。
- **批量 `SINGLE`**：单行机制不是逐行契约；改用逐条插入或要求显式键。
- **`FOLLOW_UP` 无键**：无法确定行；建议返回 `NONE`。
- **复合键/字符串键配 `LAST_INSERT_ID`**：不适用，建议不会选它。
- **生成键无读回**：只有调用方提供键时写入才完整；否则键保持未知，写路径会报告。

共享契约位于 testsuite 的
`feature/basic/dml/test_dml_returning_suggestion_contract.py`，各后端只 re-export。
DDL 答案、INSERT 与读回计划三者是否一致，由
`feature/suggestions/test_generated_key_lifecycle.py` 联合验证；参见
[后端建议](suggestions.md#生成键问题)。
