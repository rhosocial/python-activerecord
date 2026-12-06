# 分区维护

`partition` 组把一个分区生命周期动词（intent）先规划、再报告，只有在你确认之后才
执行。命令组在核心包实现，每个能寻址分区 DDL 的后端都注册它，所以动词与参数在各库
一致；各库不同的是各自建议层给出的答案。

三件事按固定顺序发生，顺序本身就是安全边界：

1. **先问计划。** 了解计划不写任何东西。
2. **破坏性动词先问确认。** 非交互运行不给 `--yes` 就以退出码 5 拒绝，什么都不改。
3. **`--dry-run` 只渲染计划、不落库**——包括你根本不会真跑的动词的计划，所以 dry-run
   是读取答案的安全方式。

命令不伪造 SQL。引擎答不了某个动词时，报告说明原因并列出该后端给出的备选；引擎自行
管理分区时，报告直接这么说。

## 读报告

每个动词都会先打印一行报告：

```text
Partition change 'drop': capability=native, state=actions; 2 operation(s) ready to apply.
Partition change 'split': capability=native, state=unsupported; unaddressable; ...
```

- `capability` —— 该后端与分区的关系：`native`（有分区 DDL 且可寻址）、
  `automatic`（引擎自行分区并管理存储）、`unsupported`（完全没有分区）。
- `state` —— 这个动词的答案：`actions`（语句就绪）、`no-action`（无事可做）、
  `unsupported`（拒绝，随后打印 `reason` 与 `alternatives`）。

拒绝是结果，不是失败：退出码为 0，且什么都不会执行。

## 动词表

所有动词都接受 `--strategy`（该意图所谈的分区方案）与 `--table`（它作用的表；
默认为模型的表）。`--strategy` 接受核心包的词表——`RANGE`、`RANGE COLUMNS`、
`LIST`、`LIST COLUMNS`、`HASH`、`KEY`、`LINEAR HASH`、`LINEAR KEY`、`INTERVAL`、
`REFERENCE`、`EXPRESSION`——后端不实现的方案会作为拒绝回答，而不是用法错误：
"在没有 HASH 的引擎上要 HASH" 是关于引擎的事实，不是拼写错误。

| 动词 | 用途 | 自有参数 |
|------|------|----------|
| `build` | 在建表时声明分区 | `--key`、`--definition`、`--count`、`--subpartition-by`、`--subpartition-count`、`--interval`、`--cluster-key`、`--source` |
| `add` | 向已有表添加分区 | `--definition`、`--name`、`--subpartition-by`、`--subpartition-count` |
| `drop` | 删除分区 | `--name` |
| `split` | 拆分一个分区 | `--source`、`--target` |
| `merge` | 合并相邻分区 | `--source`、`--target` |
| `retention` | 按截止值退役旧分区 | `--definition`、`--cutoff` |
| `table_alter` | 改表的分区方案 | `--mode`、`--count` |
| `table_drop` | 删除整个分区表 | — |

`drop`、`split`、`merge`、`retention`、`table_alter`、`table_drop` 改动已经存在的
分区，因此带 `--yes`；`build` 与 `add` 只是声明分区，不带。

`--key`、`--definition`、`--name`、`--target` 可重复。

## 示例

```bash
# 渲染建表时的 PARTITION BY 子句，不写库
rhosocial-activerecord partition build --strategy RANGE \
  --model app.models:Event --table events \
  --key created_day --definition "PARTITION p0 VALUES LESS THAN (10)" --dry-run

# 添加一个分区（改动前先问）
rhosocial-activerecord partition add --strategy RANGE \
  --model app.models:Event --table events \
  --definition "PARTITION p1 VALUES LESS THAN (20)" --yes

# 按截止值退役旧分区
rhosocial-activerecord partition retention --strategy RANGE \
  --model app.models:Event --table events --cutoff 2026-01-01 --yes
```

dry-run 先打印报告，再以 `-- ` 前缀打印每条渲染出的语句，最后打印
`N statement(s) rendered; no changes written`。真实执行只打印报告和
`N statement(s) applied`；它不回显 SQL——已经执行的语句不再是计划。

## 机器可读输出

`-o json` 输出一个 JSON 对象：

```json
{
  "command": "partition",
  "intent": "table_drop",
  "capability": "native",
  "state": "actions",
  "report": "Partition change 'table_drop': ...",
  "applied": 0,
  "statements": [{"sql": "DROP TABLE events", "params": null}]
}
```

`applied` 是实际执行的语句数，所以在 `--dry-run` 下恒为 0。`statements` 只在
dry-run 下出现，承载渲染出的计划——被拒绝时它是一个空列表，这正是区分
"无事可做"与"什么都没跑"的方式。

## 后端支持

有些引擎没有可供寻址的分区，还有一种由引擎全权管理。这两种情况下命令都是报告，
而不是失败：

- `capability=automatic` —— 引擎自行分区并管理存储。没有可供命名、创建或寻址的
  分区 DDL，因此每个动词都只报告，什么都不执行。
- `capability=unsupported` —— 完全没有分区；回答相同。

需要特定服务器版本（或版本）才有分区的后端，在所连服务器低于该版本时回答方式相同：
能力取自你实际使用的这条连接的、已适配的方言。

## 从 AI 代理使用这些命令

- 先跑 `--dry-run` 并读报告：它在你就任何事之前就告诉你这个动词是否可答。
- 按 `state` 分支，别按消息文本：`actions` 表示有语句，其余表示该动词未被执行。
- 非交互环境下破坏性动词要传 `--yes`：不给就以 5 退出，什么都不碰。
- 用 `-o json` 并读 `applied`，不要在文本里数字段。
- 动词被拒绝时，读 `report` 里的 `alternatives`——例如该引擎没有 `ATTACH PARTITION`
  时给出的 `EXCHANGE PARTITION` 交换——去试那个，而不是强推被拒的拼法。