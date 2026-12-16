# 事务支持

## 概述

rhosocial-activerecord 提供事务管理器，封装 {database} 的事务语义。本节介绍 {backend} 后端的隔离级别、保存点与死锁处理。

## 事务管理器

### 同步

```python
# Using the transaction manager
with User.transaction():
    user = User(username='alice')
    user.save()
    # Transaction commits on successful exit
    # Transaction rolls back on exception
```

### 异步

```python
# Using the async transaction manager
async with User.transaction():
    user = User(username='alice')
    await user.save()
    # Transaction commits on successful exit
    # Transaction rolls back on exception
```

事务管理器同时提供同步与异步两种变体：
- `{Backend}TransactionManager` —— 同步
- `Async{Backend}TransactionManager` —— 异步

两者 API 完全相同——唯一区别是 `async with` 与 `with`。

## 内容

- [隔离级别](isolation_level.md)：{database} 特有的隔离语义
- [保存点](savepoint.md)：嵌套事务与条件回滚
- [死锁处理](deadlock.md)：{database} 死锁检测、错误码与重试策略

## 另请参阅

- [核心：并行 Worker 模式](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/scenarios/parallel_workers) —— 死锁预防原则

💡 *AI Prompt:* "隔离级别如何影响 {database} 中的并发事务？"
