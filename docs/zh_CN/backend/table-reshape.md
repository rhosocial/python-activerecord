# 跨后端的表重塑

就地 ALTER 无法表达的的结构性重写，或表的拆分与合并，由三个建议协议来规划：reshape、swap 和 copy。后端为每个决策给出值；ActiveRecord 层掌管各阶段并执行它们。本页记录每个后端公开的答案，而不是其背后的私有拼写。

## 答案矩阵

| 后端 | 路线 | Swap | Copy | 分区目标 | 原生重建 |
|---|---|---|---|---|---|
| MySQL | shadow | `atomic_multi_rename` | `insert_select` | `partition_exchange` | 拒绝 |
| MariaDB | shadow | `atomic_multi_rename` | `insert_select` | `partition_exchange` | 拒绝 |
| PostgreSQL | shadow | `transactional_renames` | `insert_select` | `partition_attach` | 有限，由声明驱动 |
| Oracle | shadow | `sequential_window` | `insert_select` | `partition_exchange` | 拒绝 |
| SQL Server | shadow | `sequential_window` | `insert_select` | switch | 拒绝 |
| Snowflake | shadow | `swap_with`（替换）、rename（新名称） | `insert_select` | 无 | 拒绝 |
| ClickHouse | shadow | 原子 rename（新名称）、顺序窗口（替换） | `insert_select` | `partition_attach` | 有限的 `MODIFY COLUMN` |
| Firebird | 拒绝 | `unsupported` | 仅 `insert_select` | 无 | 拒绝 |
| BigQuery | shadow | 原子 rename（新名称）、顺序窗口（替换） | `insert_select` | 无 | 拒绝 |
| SQLite | shadow | `transactional_renames` | `insert_select` | 无 | 不适用 |

所有后端都通过同一个 reshape 协议回答拆分与合并：每个目标一张暂存表并复制一次（拆分），或每个源复制到同一张暂存表（合并），再按目标进行 swap。shadow swap 需要重命名表；Firebird 没有重命名，因此即使它的复制路线可用，其 reshape 也是明确的拒绝。

## 答案携带什么

有值的 reshape 答案携带 `swaps` 与 `copies` 元组。`NATIVE` 路线则携带可执行的 `NativeRebuildPlan`。拒绝是空的，说明原因，并指向 `ChangePointFallback`。没有语句的步骤不可执行，永远不会被当作完成。

暂存表由调用方以完整的 `CreateTableStatement` 声明，因此它的列、键、约束和分区都能在重命名后保留。能延续旧结构的后端可以接受缺省的声明（例如 `CREATE TABLE ... LIKE`）；不能的后端会拒绝并要求提供声明。

`insert_select` 复制由 ActiveRecord 层根据后端的 `chunk_key` 和批量上限构造成通用 DML 批次。Exchange、attach、switch 和原生复制携带各自的语句。除非后端公开真正的变更捕获路线，否则在线复制一律拒绝；目前没有后端提供。

## Swap 形式

替换（replace）用暂存的后继表换掉现有表并保留备份；拆分分支或合并目标则以新名称让新的暂存表可见，不留备份。答案会报告 `atomic`、窗口和回滚语句。顺序窗口意味着旧名称会短暂缺席；它永远不会被报告为原子。

## 该家族的共同拒绝

- 在线复制或重塑
- 有具名依赖方但没有重建语句（`DependentsPolicy.BLOCK`）
- 不是可执行 `CreateTableStatement` 的声明
- 缺少规则的拆分/合并
- `INSERT ... SELECT` 没有可推导的 chunk key
- 后端没有 exchange/attach 形式的目标分区
- 引擎无法重建的搜索索引、内联索引或约束

各后端的细节与确切的 SQL 在各后端自己的建议测试中。共享契约在每个方言上运行相同的 reshape、swap 和 copy 请求，只接受完整的载荷或明确的拒绝。
