# 后端建议 (Backend Suggestions)

后端要回答两类不同的问题：

- **这里能不能写？** 能力探针（`supports_*`、`format_data_type_*`、`supports_returning_*`）
  回答某种语法是否存在、能否渲染。
- **这里应该怎么做？** 建议（`suggest_*`）回答，结合方言的版本与特性，调用方应当采用
  哪种机制或哪种声明。

能力是开关，建议是策略值。二者不能互相冒充：方言能拼出 `RETURNING`，也可能出于策略
选择别的读回路线；后端没有 `AUTO_INCREMENT` 标记，也仍然可以用自己的 rowid 别名子句
生成整型键。

所有建议只放在两个固定位置：

| 层 | 位置 |
|---|---|
| 协议与值对象 | `rhosocial.activerecord.backend.suggestion.protocols` 与 `.definitions` |
| 后端实现 | `rhosocial.activerecord.backend.impl.<backend>.suggestion` |

请求里只放 ActiveRecord 层能统一提供的事实。版本（`self.version`）与连接状态留在方言
或后端上；建议层从不渲染 SQL，也不查询数据库。

## 建议家族总表

| 家族 | 协议与方法 | 值对象 |
|---|---|---|
| 数据类型 | `DataTypeSuggestionSupport`：`suggest_data_types`、`suggest_specific_data_types`、`suggest_substitute_types`；`ColumnTypeSuggestionSupport`：`suggest_column_types`、`suggest_specific_column_types`；`DataAdapterSuggestionSupport`：`suggest_data_adapters`、`suggest_specific_data_adapters` —— **3 个协议、7 个方法** | `DataTypeSuggestion`、`SpecificDataTypeSuggestion`、`SubstituteTypeSuggestion`、`ColumnTypeSuggestion`、`SpecificColumnTypeSuggestion`、`DataAdapterSuggestion`、`SpecificDataAdapterSuggestion` |
| 函数 | `FunctionSuggestionSupport.suggest_functions`；`StringConcatenationSuggestionSupport.suggest_string_concatenation` —— **2 个方法** | `FunctionSuggestion`、`StringConcatenationSuggestion` |
| 生成键 | `GeneratedKeySuggestionSupport.suggest_generated_key` | `GeneratedKeyRequest` / `GeneratedKeySuggestion` |
| DML 返回 | `DMLReturningSuggestionSupport.suggest_dml_returning` —— **1 个方法** | `DMLReturningRequest` / `DMLReturningSuggestion` |
| 表生命周期 | `suggest_create_table`、`suggest_drop_table`、`suggest_alter_<operation>` —— **每个方法各收一个请求** | `CreateTableRequest` / `DropTableRequest` / `Alter<Operation>Request` 与各自的答案 |
| 分区 DDL | 每个 `PartitionOperation` 对应一个 `suggest_partition_<operation>`（build、add、drop、truncate、detach、attach、exchange、split、merge、coalesce、remove_partitioning、move、analyze、check、optimize、rebuild、repair、retention、table_drop 以及 `sub_*` 变体）—— **每个操作一个协议、一个方法** | 每个操作一对 `Partition<Operation>Request` / `Partition<Operation>Suggestion` |
| 迁移变更点 | `suggest_column_reorder`、`suggest_table_index_change`、`suggest_table_constraint_change`、`suggest_partition_scheme_change` —— **4 个方法** | `ColumnReorderSuggestion`、`TableIndexChangeSuggestion`、`TableConstraintChangeSuggestion`、`PartitionSchemeChangeSuggestion` |
| 效率建议 | `suggest_batch_limits`、`suggest_explain_format`、`suggest_index_types`、`suggest_isolation_levels` —— **4 个方法** | `BatchLimitsSuggestion`、`ExplainFormatSuggestion`、`IndexTypeSuggestion`、`IsolationLevelsSuggestion` |
| 表级选项 | `suggest_create_table_layout`、`suggest_storage_engine`、`suggest_text_encoding` —— **3 个方法** | `CreateTableLayoutSuggestion`、`StorageEngineSuggestion`、`TextEncodingSuggestion` |

前四族决定语句*是什么*；其余各族回答*对这台引擎该怎么做*。本页说明这些答案如何互相
咬合。类型与写回各有专页；这里讲共同模型、生成键答案、分区与变更点词汇，以及效率
建议。

## 三条必须自洽的联动链

建议只有和服务器实际行为一致才有意义。数据类四族构成三条端到端链路：

### 1. 类型三表 → 建表 → 绑定与读回

裸 Python 字段由三个答案共同决定：

1. **列类**——`Model.c.<字段>` 能做什么（`suggest_column_types()`）；
2. **DDL 声明**——列建成什么类型（`suggest_data_types()`，后端自有值类再查
   `suggest_specific_data_types()`）；
3. **适配器**——值在驱动边界如何转换（`suggest_data_adapters()`，再查
   `suggest_specific_data_adapters()`）。

三张表描述的是同一个值。经建议适配器写入的字段，读回后必须相等；表里的声明也必须
就是服务器真正存下的声明。

### 2. 生成键：建议 → 建表 → 读回计划

`suggest_generated_key` 给出机制、要渲染的子句或存储类型，以及每个请求选项是否被接受。
列定义承载该机制：`column_parts(dialect, IntegerType(dialect))` 返回存储类型以及
`ColumnDefinition` 可接受的属性，于是迁移拼出的 `CREATE TABLE` 就是后端回答的那张表。
DML 建议再为同一个键选择读回路线。`actionable=True` 但读回计划是 `NONE` 的答案，是一个
被明确报告的分裂，而不是“值一定能返回”的承诺。

### 3. 函数与拼接 → 带类型列 → 执行

`suggest_string_concatenation()` 说明该方言如何拼接文本：返回函数名，或返回 `None`
表示使用 `||` 运算符。若返回了函数名，该名字必须在 `suggest_functions()` 里。之后，
渲染出的表达式在由类型表解析出的列上执行，结果再经适配器表读回。

## 生成键问题

`suggest_generated_key(request)` 是 DDL 层唯一的生成键答案。旧的一参数
`suggest_generated_value(default_type)` 已退役，不再有回退路径：方言要么实现该协议，
要么由 `column_parts` 保留调用方给的普通存储类型、不追加任何属性。回答为 `UNSUPPORTED`，
或回答为 `SEQUENCE`（列定义无法创建 sequence 对象）时，`column_parts` 抛出
`UnsupportedFeatureError`，而不是加上引擎没有的子句。

下面是一个整数主键的完整路径，从建议到迁移实际执行的那条语句（`dialect` 为实现该协议的
任意方言）：

```python
from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType
from rhosocial.activerecord.backend.suggestion import column_parts

# 方言回答“这个引擎如何声明并提供主键？”。
id_type, id_attributes = column_parts(dialect, IntegerType(dialect))

create_users = CreateTableStatement(
    dialect,
    Table(dialect, "users"),
    [
        ColumnDefinition(
            dialect,
            "id",
            id_type,
            constraints=[
                ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))
            ],
            attributes=id_attributes,
        ),
        ColumnDefinition(
            dialect,
            "name",
            TextType(dialect),
            constraints=[
                ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect))
            ],
        ),
    ],
)

sql, params = create_users.to_sql()   # 预览 / 试运行
```

提交语句本身，而不是字符串：在 `@migration` 函数里 `ctx.apply(create_users)` 会为
`--dry-run` 渲染它、为真实执行运行它；迁移之外的执行走
`backend.execute(*create_users.to_sql(), options=ExecutionOptions(stmt_type=StatementType.DDL))`
—— 详见[迁移](../migration/README.md)。

### 请求字段

| 字段 | 含义 |
|---|---|
| `default_type` | 没有 identity 标记时调用方原本会声明的 `DataType`；方言可以替换它（如 `SERIAL`） |
| `preference` | 调用方要求的机制；**默认 `ANY`** |
| `options` | `GeneratedKeyOptions`：`generation`、`start`、`increment`、`minvalue`、`maxvalue`、`cycle` |
| `declared` | 模型带显式 `IdentityAttribute` 时为 `True`，用于区别于框架推断的键 |
| `namespace` | 可选的 sequence 命名空间 |
| `owner` | 可选的 sequence 归属，通常是 `table.column` |

`GeneratedKeyOptions.generation` 只能是 `BY DEFAULT` 或 `ALWAYS`；构造时其它值会被拒绝。

### 偏好与“绝不静默替换”

| 偏好 | 含义 |
|---|---|
| `ANY` | 要方言文档中的默认机制 |
| `AUTO_INCREMENT` | 裸自增标记 |
| `IDENTITY` | 行内 identity 列 |
| `SERIAL` | 把机制嵌进类型里的 serial 类型 |
| `SEQUENCE` | 独立的 sequence 对象 |

`ANY` 是默认值，因为多数调用方没有机制偏好：他们要的是“这里生成一个数据库键”。具名偏好
则是明确要求。方言无法表达时，答案必须是：

- `action = UNSUPPORTED`；
- `mechanism = NONE`；
- `alternatives` 列出该方言实际提供的机制；
- `reason` 说明拒绝原因。

方言绝不静默替换成调用方没要求的机制。`origin = SUBSTITUTED` 只留给明确允许替换的调用
方使用；默认答案不会走这条路径。

### 答案字段

| 字段 | 含义 |
|---|---|
| `mechanism` | `AUTO_INCREMENT`、`IDENTITY`、`SERIAL`、`SEQUENCE`、`CLIENT`、`NONE` |
| `origin` | `NATIVE`、`EMULATED`、`SUBSTITUTED`、`ABSENT` |
| `action` | `GENERATE`、`EMBED_IN_TYPE`、`NO_ACTION`、`UNSUPPORTED` |
| `storage_type` | 答案需要改变列声明时，列应使用的类型 |
| `clause` | 追加到列上的表达式（`GENERATE`） |
| `options` | 逐项报告：`honoured`，被拒绝时带 `reason` |
| `sequence` | `mechanism = SEQUENCE` 时的 `GeneratedKeySequencePlan` |
| `alternatives` | 偏好被拒绝时给出的可选机制 |
| `reason` | 人类可读的说明；拒绝时必须给出 |

`actionable` 对 `GENERATE` 与 `EMBED_IN_TYPE` 为真。`NO_ACTION` 表示这是普通列，不需要
追加任何东西；`UNSUPPORTED` 表示要求的机制根本无法表达。完全不声明键机制的后端即使收到
具名偏好也可能回答 `NO_ACTION`（dummy 方言就是如此）：这表示“该字段就是普通列”，与
`UNSUPPORTED`（“你要求的机制无法表达”）含义不同。`CLIENT` 表示值由应用提供，不是
数据库生成的键；`NONE` 与 `UNSUPPORTED` / `ABSENT` 搭配使用。

`origin` 说明机制来源：

| 来源 | 含义 |
|---|---|
| `NATIVE` | 引擎自身具备该机制 |
| `EMULATED` | 后端用其它原语拼出该机制 |
| `SUBSTITUTED` | 调用方明确允许了替换 |
| `ABSENT` | 没有可用机制 |

值对象会在构造时保持内部一致：`UNSUPPORTED` 不能带子句；`EMBED_IN_TYPE` 必须带
`storage_type`；`SEQUENCE` 必须带 sequence 计划，而其它机制不得带计划。

例如，SQLite 对 `ANY` 与 `AUTO_INCREMENT` 返回 `mechanism=AUTO_INCREMENT`、
`origin=NATIVE`、`action=GENERATE`，并给出自己的 rowid 别名子句（`AUTOINCREMENT`）。
`IDENTITY`、`SERIAL`、`SEQUENCE` 会以 `alternatives=(AUTO_INCREMENT,)` 被拒绝；它不
会假装自己具备这些机制。

### 选项逐项报告

`option_reports` 只记录调用方真正要求的选项：

- `generation` 只有在 `ALWAYS` 时才算“被要求”（`BY DEFAULT` 等于没有要求）；
- `start`、`increment`、`minvalue`、`maxvalue`、`cycle` 被设置时才算；
- 每个被要求的选项都得到 `honoured=True` 或 `honoured=False`，以及方言给出的原因。

`accepted_option_values` 负责把存活的选项转成子句关键字参数。`cycle=False` 会转成
`no_cycle=True`，因为 identity 语法里 cycle 控制有两种拼写；被拒绝的选项会被丢弃，
而不是改写成别的含义。

当模型显式声明了 `IdentityAttribute`，方言拒绝的选项会逐项记录在答案的 `options` 中，
并带上该方言给出的 `reason`。`accepted_option_values` 负责把存活的选项转成子句关键字
参数；被拒绝的选项会被丢弃，而不是改写成别的含义。由 `Optional[int]` 推断出来的键则会
退化成普通列，这样同一份共享 fixture 也能在没有 identity 机制的后端上使用。

### Sequence 答案

`SEQUENCE` 答案携带 `GeneratedKeySequencePlan`：

| 字段 | 含义 |
|---|---|
| `create` | 调用方是否需要创建 sequence 对象 |
| `name` | 方言建议的名字；`None` 表示由调用方命名 |
| `owned_by` | 方言支持归属时，拥有该 sequence 的列 |
| `options` | 存活的逐项报告 |

计划是配方，不是 SQL。列本身不带 sequence 子句；调用方创建对象，并把它的下一个值接到
列默认值上。有 sequence 但不支持归属的方言会把 `owned_by` 留空，而不是编造归属子句。

## 函数目录

`FunctionSuggestion` 持有的是**受支持集合**：

```python
catalogue = dialect.suggest_functions()
assert isinstance(catalogue.functions, frozenset)
assert "upper" in catalogue          # 成员关系就是全部答案
```

这里没有逐名布尔值，也没有逐名原因。名字不在集合里，就是没有声明支持它。后端若需要
跟踪版本窗口或扩展可用性，仍由它自己的探针（例如 `is_json_function_available`）负责
解释某个名字为何缺席。

`state` 使用共享的值词汇：非空目录为 `valued`，空目录为 `absent`。完全没有目录的后端是解析层的结构性跳过（`implemented=False`），绝不是值状态。

拼接答案是另一个单值建议：`StringConcatenationSuggestion(mechanism=..., function=...)`。
`mechanism=OPERATOR`（无函数名）表示方言用 `||` 运算符拼接；`mechanism=FUNCTION` 时，函数名也必须出现在上面的目录中。

## 表生命周期词汇

表是一张对象图，不只是一组列。生命周期请求在三个时刻描述同一张图：

| 对象 | CREATE 请求 | DROP 请求 | ALTER 请求 |
|---|---|---|---|
| 表 | `table`、`table_kind` | `table` 与修饰符 | `AlterRenameTableRequest`、`AlterTableOptionsRequest` |
| 列 | `columns`（`ColumnShape`） | — | `AlterAddColumnRequest`、`AlterDropColumnRequest`、`AlterRenameColumnRequest`、`AlterModifyColumnRequest`、`AlterReorderColumnRequest` |
| 主键 | `primary_key`（`PrimaryKeyShape`） | — | `AlterAddPrimaryKeyRequest`、`AlterDropPrimaryKeyRequest` |
| 索引 | `indexes`（`IndexShape`，带 `declaration`） | — | `AlterAddIndexRequest`、`AlterDropIndexRequest`、`AlterRenameIndexRequest` |
| 约束 | `constraints`（`ConstraintShape`：kind、name、columns、references、declaration） | `inbound_foreign_keys`（依赖对象） | `AlterAddConstraintRequest`、`AlterDropConstraintRequest`、`AlterRenameConstraintRequest` |
| 注释 | `comments`（`CommentShape`，带文本） | — | `AlterCommentRequest` |
| 序列 | `generated_key`（`GeneratedKeyRequest`） | `owned_sequences` / `external_sequences` | `AlterCreateSequenceRequest`、`AlterDropSequenceRequest`、`AlterAlterSequenceRequest` |
| 分区 | `partition`（一个 `PartitionRequestBase`） | `partitioned` 标志 | `AlterPartitionRequest`（`change` 是一个 `PartitionRequestBase`） |
| 表选项 | `table_options`、`storage`、`tablespace`、`inherits`、`if_not_exists` | — | `AlterTableOptionsRequest` |

答案始终是有序计划，不是扁平猜测。CREATE 正常返回 ABSORBED + steps；ALTER 满足请求时返回 VALUED + 完整 statements，ABSORBED 只表示变更已由别处携带，不表示由上层补写；DROP 返回 VALUED + statements，后端直接给出可执行链。

`TableStepRole` 命名 CREATE/DROP 的位置（`GENERATED_KEY_OBJECT`、`TABLE`、
`PARTITION_CHILD`、`INDEX`、`COMMENT`、`CONSTRAINT`、`DEPENDENT_CONSTRAINT`、
`SEQUENCE`）。`AlterStepRole` 命名 ALTER 的位置（`DROP_DEPENDENT_CONSTRAINT`、
`DROP_CONSTRAINT`、`DROP_INDEX`、`DROP_COLUMN`、`MODIFY_COLUMN`、`ADD_COLUMN`、
`RENAME_COLUMN`、`REORDER_COLUMN`、`ADD_INDEX`、`ADD_CONSTRAINT`、`COMMENT`、
`SEQUENCE_CREATE`、`SEQUENCE_DROP`、`PARTITION_CHANGE`、`RENAME_TABLE`、
`TABLE_OPTIONS`、`REBUILD`）。无法就地完成的变更由后端给出 `TableRebuildPlan`，
走 `REBUILD` 路线，而不是编造一条就地语句。

`failure_policy` 与 `advisories` 与 CREATE/DROP 共用：不能回滚的链只能是
`STOP_AND_REPORT`，绝不声称 `ATOMIC`。

需要数据转移的 schema 变更（NOT NULL 回填、收窄类型、rebuild 复制）带
`requires_data`；后端能给出路线时再带 `DataMovePlan`。`requires_data` 而 `data`
为空即为不完整：消费方不得把行数据未处理的 DDL 直接执行。数据转移刻意使用独立
词汇（`DataMoveRole`：copy、backfill、transform、validate、cleanup、archive），
有自己的分批、幂等与重启语义；目前**没有** `suggest_data_move` 协议。

## 分区 DDL 词汇

每个分区维护意图都有自己的请求类、协议与答案类。`PartitionOperation` 是意图的
封闭词汇（`BUILD`、`ADD`、`DROP`、`TRUNCATE`、`DETACH`、`ATTACH`、`EXCHANGE`、
`SPLIT`、`MERGE`、`COALESCE`、`REMOVE_PARTITIONING`、`MOVE`、`ANALYZE`、
`CHECK`、`OPTIMIZE`、`REBUILD`、`REPAIR`、`RETENTION`、`TABLE_DROP` 以及
`SUB_*` 变体）。请求类按操作命名（`PartitionBuildRequest`、`PartitionAddRequest`……），
只声明该操作真正读取的字段；`request.operation` 是类的身份，不是可写字段。

`PartitionRequestBase` 提供共同形态：

| 字段 | 含义 |
|---|---|
| `strategy` | 声明使用的 `PartitionStrategy` |
| `requested` | 需要报告的 `PartitionProperty`；为空表示该操作的默认集合 |
| `table` | 操作指向的表表达式 |

请求与答案中的每个封闭集合都是枚举：

| 枚举 | 位置 |
|---|---|
| `PartitionStrategy` | `request.strategy`（RANGE、RANGE COLUMNS、LIST、LIST COLUMNS、HASH、LINEAR HASH、KEY、LINEAR KEY、INTERVAL、REFERENCE、EXPRESSION） |
| `PartitionKeyForm` | 键指向什么：表达式、列或元组 |
| `PartitionOperation` | 意图，既在请求上，也在 `answer.alternatives` 中 |
| `PartitionProperty` | 请求可以要求报告的属性 |
| `PartitionMoveTarget` | 分区存储移动的目标 |
| `SuggestionAnswerStatus` / `SuggestionValueState` | 每个分区值共享的词汇：`satisfied` / `refused` 与 `valued` / `absorbed` / `absent`（结构性跳过属于解析层，不是值状态） |

当操作会读取时，请求还携带 `subpartition`、`interval`、`cluster_keys`、`source`，
使方言无需鸭子类型的 plan 对象即可表达嵌套分区、间隔边界、BigQuery 聚簇与
Oracle 引用分区：

```python
from rhosocial.activerecord.backend.suggestion import (
    PartitionBuildRequest,
    PartitionStrategy,
    PartitionSubpartition,
)

request = PartitionBuildRequest(
    strategy=PartitionStrategy.RANGE,
    keys=("created_at",),
    definitions=(...),
    subpartition=PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2),
)
answer = dialect.suggest_partition_build(request)
```

每个答案都是该操作自己的值类型（`PartitionBuildSuggestion`、
`PartitionAddSuggestion`……），报告 `status`（`satisfied` / `refused`）与
`state`（`valued` / `absorbed` / `absent`），并带有 `operations`（有价值时可执行的
表达式链）、`alternatives`（调用方可改试的 `PartitionOperation` 元组）与
`property_reports`（每个请求属性一个 `SuggestionPropertyReport`，含 `honoured`
和可选的 `reason`）。被拒绝的答案一定是 `absent`，至少给出一个替代操作，且绝不
携带 operations；这些状态绝不互相合并。

## 迁移变更点

两份模型声明之间的 schema 变更会解析为四个决策点，每个决策点对应一条建议：

| 决策点 | 标签 | 建议方法 |
|---|---|---|
| 列重排 | `column_reorder` | `suggest_column_reorder` |
| 表索引变更 | `table_index_change` | `suggest_table_index_change` |
| 表约束变更 | `table_constraint_change` | `suggest_table_constraint_change` |
| 分区方案变更 | `partition_scheme_change` | `suggest_partition_scheme_change` |

每个决策点的答案与分区动词同为三态：一条*已有*表达式实例组成的元组（本后端支持
的调用链——直接执行）、`False`（后端无法自动处理此变更，带 `reason` 与
`alternatives`）、或 `None`（无需动作，或协议未作答）。未实现该协议的后端是
**结构性缺席**，不是"显式不支持"——消费方把"没有协议"与"回答了 `False`"报成不同
的结论。

`alternatives` 是封闭词汇 `ChangePointFallback`——剩下的那条路线的**种类**，
不是它的文字：

| 成员 | 含义 |
|---|---|
| `MIGRATION` | 把变更拿到本语句之外做（迁移步骤、独立语句、直接操作的命名对象） |
| `SEPARATE_STATEMENT` | 引擎要求它成为独立的语句 |
| `REBUILD` | 按目标形状重建对象 |
| `SUPPLY_FIELD` | 请求缺少一件指名的事实（表名、索引名、约束名……） |
| `SUPPLY_DECLARATION` | 补上变更点自己无法解析的活声明 |
| `OTHER_CLAUSE` | 引擎为同一意图提供了别的子句 |
| `AUTHORISED_PLAN` | 变更执行前必须有一份显式授权的计划 |

人读的措辞留在 `reason`；成员是 `str`-Enum，因此历史上的字符串比较在封闭类型之下
依然成立。分区*方案变更*点属于本家族（其 `alternatives` 为
`ChangePointFallback`）；上节的分区*生命周期*操作仍用 `PartitionOperation`。

这些答案的消费方是拥有语句的迁移：它向后端提问（`suggest_create_table`、
`suggest_alter_<operation>`、上面的变更点），拿到可以应用的表达式实例，或拿到一份带
`reason` 与 `alternatives` 的拒绝；随后把前者拼进真正执行的语句。拒绝是调用方要报告的
结果，绝不是被静默跳过的表，也不是被改写的请求。

## 效率建议

效率建议是建议，不是命令。ActiveRecord 层**按建议执行**；必要参数缺失时只发警告，
然后按未优化的方式执行。它不阻止操作、不改写调用方代码、不读实时数据库状态、也不
跑 `EXPLAIN` 去验证建议是否成立。

| 家族 | 值对象 | 调用方层如何用它 |
|---|---|---|
| 批量上限 | `BatchLimitsSuggestion`（`max_rows`、`max_parameters`、`max_sql_length`、`default_rows`） | 批量路径用 `rows_per_batch(parameters_per_row)` 问一条语句能安全承载的最大行数，调用方未指定时用 `default_batch_size(fallback)`。`None` 表示没有静态上限；答案为 `0` 表示一行就已超出参数预算，调用方必须拒绝，而不是发出装不下的语句。声明的上限必须是语句真发得出去的，不能只取服务器文档最大值。 |
| EXPLAIN 格式 | `ExplainFormatSuggestion`（`format`、`reason`） | `ExplainOptions.resolve` 只在调用方未指定格式、且该格式的能力开关允许时，才把方言推荐填进去。显式的 `format` / `format_name` 永远优先；结构性缺席的探针保持历史上的"无 FORMAT 子句"行为。 |
| 索引类型 | `IndexTypeSuggestion`（`types`、`type`、`alternatives`、`reason`） | 与函数目录一样是集合：`verdict(name)` 回答 `listed` / `unlisted` / `absent`，"本后端没有集合"与"集合存在但该成员缺席"可区分。 |
| 隔离级别 | `IsolationLevelsSuggestion`（`levels`、`level`、`alternatives`、`reason`） | 同为三态集合。事务管理器把它当能力问题应用：不在 `listed` 中的级别会抛 `UnsupportedIsolationLevelError`；无探针的方言保持历史上的不校验行为。这一族是门禁，不是优化。 |

内省范围刻意**不**做建议：目录由各范围的能力开关推导而来
（`backend.introspection.introspection_scopes`），同一答案只有一处，不会有第二份
契约可以漂移。

第三个批量维度 `max_sql_length` 以**渲染后 SQL 的字符数**计量，且只在执行边界检查、
更早一概不查——表达式方言系统不渲染 SQL，构建表达式时无从得知长度。
`backend.execute` / `backend.execute_many`（以及绕过它们的批量路径）把绑定参数个数与
渲染长度对照后端声明，一次性警告，同时点名两个维度与"语句照常执行"：
`StatementScaleWarning` 绝不拒绝，后端未声明的维度也绝不触发。字面量 IN 列表正由此
被捕获——它不绑定任何参数，计数维度看不见它，而其渲染文本巨大。

表级选项补全全景：`suggest_create_table_layout`（单条 `CREATE TABLE` 内联还是拆成
多条语句）是调用方在拼装语句时采用的一种策略——`state` 为 `"absent"` 且带
`alternatives` 与 `reason` 是一次被报告的拒绝，而不是被静默跳过的表；
`suggest_storage_engine` 与 `suggest_text_encoding` 报告本方言推荐的引擎，同样带
`reason` 字段承载人读措辞。

## 覆盖建议

建议是默认值，不是命令。模型可以给出自己的答案：

| 声明 | 覆盖对象 | 效果 |
|---|---|---|
| `UseSqlType(...)` | `suggest_data_types` / `suggest_specific_data_types` | 选择 DDL 存储声明；候选按顺序保留，第一个可渲染者胜出 |
| `UseColumnType(...)` | `suggest_column_types` / `suggest_specific_column_types` | 选择 `Model.c.<字段>` 背后的操作集；不影响存储 |
| `UseAdapter(adapter, target_type)` | `suggest_data_adapters` / `suggest_specific_data_adapters` | 选择字段在驱动边界的值转换 |
| `UseColumnAttributes(IdentityAttribute(...))` | `suggest_generated_key` | 显式声明生成键，并把 `request.declared` 置为 `True`；携带 `generation`、`start`、`increment`、`minvalue`、`maxvalue`、`cycle` |

用户声明优先于建议默认值。两个类型侧标记刻意相互独立：一个字段可以存成一种类型，却提供
另一种类型的操作，框架不会替它们对齐。方言无法满足的显式 identity 会报错，而不是静默
退化。

`UseSqlType` 声明 JSON 系类型（`JsonType`、`JsonBType`，或二者在后端的子类）时，它比 DDL
多管一层：带这类声明的 `list` / `dict` 字段选择后端的 JSON 数据适配器，而不是按 Python 注解
选出的适配器。这正是 JSON 列能存 Python 列表的原因——后端为 `list` 注解建议的数组适配器一旦
接手，写进 JSON 列的就会是数组字面量。其余 `UseSqlType` 声明不影响值转换，显式 `UseAdapter`
仍然优先于两者。

```python
from typing import Annotated, Optional
from rhosocial.activerecord.base import (
    IdentityAttribute,
    UseAdapter,
    UseColumnAttributes,
    UseColumnType,
    UseSqlType,
)
from rhosocial.activerecord.backend.expression import StringColumn
from rhosocial.activerecord.backend.expression.types import IntegerType, TextType

class Explicit(ActiveRecord):
    id: Annotated[Optional[int], UseColumnAttributes(IdentityAttribute())] = None
    value: Annotated[int, UseSqlType(TextType()), UseColumnType(StringColumn)]
```

## 后端作者清单

建议层遵循十一条规则，由
`.claude/skills/dev-suggestion-contract/scripts/check_suggestion_contracts.py` 检查：

| 规则 | 要求 |
|---|---|
| SG-01 | 建议协议只包含 `suggest_*` 动作 |
| SG-02 | 参数形态：零参数查表，或恰好一个带注解的 request 值对象（每个分区操作接收自己的 `Partition<Operation>Request`） |
| SG-03 | 不得有 `context` / `ctx` 参数——上下文放进 frozen 请求对象 |
| SG-04 | 每个参数都有类型注解，且不得为 `Any` |
| SG-05 | 协议与后端实现的每个方法都有返回注解 |
| SG-06 | 建议值与请求值必须是 `@dataclass(frozen=True)` |
| SG-07 | 后端实现返回协议约定的值类型，不得退化为裸 `str` / `dict` / `list` |
| SG-08 | 建议模块不得含 SQL 文本、`RawSQL` 或数据库调用 |
| SG-09 | 协议基类排在实现 mixin 之后，或干脆不进方言 bases |
| SG-10 | 不得使用 `*args` / `**kwargs` |
| SG-11 | `suggest_*` 实现只能位于固定命名空间：核心 `backend.suggestion`，后端 `backend.impl.<name>.suggestion` |

七个类型建议模块按各自家族命名，契约测试同时检查模块存在与归属：

| 模块 | 方法 |
|---|---|
| `data_type_suggestion` | `suggest_data_types` |
| `specific_data_type_suggestion` | `suggest_specific_data_types` |
| `substitute_type_suggestion` | `suggest_substitute_types` |
| `column_type_suggestion` | `suggest_column_types` |
| `specific_column_type_suggestion` | `suggest_specific_column_types` |
| `data_adapter_suggestion` | `suggest_data_adapters` |
| `specific_data_adapter_suggestion` | `suggest_specific_data_adapters` |

生成键、函数与 DML 答案沿用同一约定（`generated_key_suggestion`、
`function_suggestion`、`dml_returning_suggestion`）。未实现某协议的后端会被结构性跳过，
而不是判失败；一旦实现，就必须满足完整契约。

## 契约与联合测试

分组契约位于 testsuite：

- [类型建议](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/basic/ddl/test_data_type_suggestion_contract.py)
  ——框架键全部作答、声明可渲染、表是每次新建的、模块位置正确；
- [DML 返回](https://github.com/rhosocial/python-activerecord-testsuite/blob/main/src/rhosocial/activerecord/testsuite/feature/basic/dml/test_dml_returning_suggestion_contract.py)
  ——可写性与读回策略、紧跟回查计划、作用域。

数据类四族的联合验证入口是 `feature/suggestions/`（本仓库通过
[`tests/.../feature/suggestions/`](../../../tests/rhosocial/activerecord_test/feature/suggestions/)
桥接）：

| 测试 | 证明什么 |
|---|---|
| `test_type_triad_lifecycle.py` | 一个裸字段经三张类型表声明、绑定并原样读回 |
| `test_generated_key_lifecycle.py` | DDL 答案就是表里的机制，INSERT 拿到键，读回计划确实能返回它 |
| `test_function_over_typed_columns.py` | 拼接答案在目录中、能渲染、能执行 |
| `test_suggestion_shape.py` | 偏好要么被满足要么被拒绝（绝不替换）；读回不以 DDL 拒绝的键为前提；目录是受支持集合 |

这里失败，意味着建议与自己的后端不一致；跳过则是被文档记录的缺失机制，绝不是被稀释的
断言。

## 相关文档

- [数据类型](expression/types.md) —— 类型三表契约与 `FRAMEWORK_PYTHON_TYPES`
- [DML 写回](dml_returning.md) —— 读回计划与 identity/sequence 矩阵
- [模型定义：ModelDDLDeclaration 声明](../modeling/ddl_source.md) —— 声明如何交到方言
- [自定义后端](custom_backend.md) —— 后端在哪里实现自己的建议
- [可执行示例](../../examples/chapter_03_modeling/suggestion_resolution.py) —— 在 SQLite 上演示类型三表、生成键、拼接与显式覆盖
