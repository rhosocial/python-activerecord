# {database} 特有功能

本节介绍 {database} 与其他后端不同的特有功能。rhosocial-activerecord 的许多功能采用两层架构：**核心层**提供通用接口与默认实现，而每个后端的**方言层**负责覆盖格式化并添加后端特有的能力。

阅读本节中的某项功能时，请留意它是后端特有的扩展，还是核心功能在后端特有的格式化实现——文档会指明适用的是哪一层。

## 内容

- [方言表达式](dialect.md)：两层表达式系统 —— 通用核心与 {database} 特有的覆盖
- [字段类型](field_types.md)：核心 DataType 层级与 {database} 特有的类型扩展
- [索引](indexing.md)：{database} 特有的索引类型与优化策略
- [EXPLAIN](explain.md)：查询执行计划分析（{database} 特有语法）
- [内省](introspection.md)：数据库元数据查询与模式检查
- [分区](partition.md)：表分区（{database} 特有，可选）

## 功能亮点

| 功能 | 通用层 | {database} 特有层 |
|---------|-------------|---------------------------|
| 表达式 | 核心表达式类（Column、Parameter、FunctionCall 等） | 方言覆盖与 {database} 特有的表达式类 |
| 类型系统 | 核心 DataType 层级（IntegerType、VarCharType 等） | {database} 特有的 DataType 子类与类型适配器 |
| EXPLAIN | ExplainStatement 接口 | {database} 特有的 EXPLAIN 语法与结果解析 |
| 内省 | Introspector 接口 | {database} 特有的元数据查询 |

## 相关主题

- [类型适配器](../type_adapters/README.md) —— 类型映射与自定义适配器
- [DDL 操作](../../../modeling/ddl.md) —— 模式管理
- [核心：表达式系统](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend/expression)
- [核心：后端系统](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/backend)
