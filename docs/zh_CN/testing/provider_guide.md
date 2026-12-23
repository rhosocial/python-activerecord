# Testsuite Provider 指南

`python-activerecord-testsuite` 定义了一套标准的、每个后端都必须通过的行为测试。要在你的数据库上运行这些测试，你需要实现一个 **Provider**——一个知道如何建表、管理连接并在每个测试后清理的小模块。

概念很直接：测试套件本身与数据库无关。它调用通用操作，如"创建名为 `users` 的表"、"向 `posts` 插入一行"。Provider 把这些翻译成适合你的数据库的 SQL，并管理测试环境的生命周期。

## Provider 做什么

Provider 有两个阶段：setup 与 teardown。

在 setup 阶段，Provider 创建数据库模式（表、索引以及你的数据库需要的一切自定义类型），打开连接，并把测试模型配置为使用你的后端。随后测试套件在该环境上运行标准测试用例。

在 teardown 阶段，Provider 必须按正确的顺序撤销它创建的一切。大多数 provider 的 bug 就出在这里。

### 清理顺序问题

清理必须遵循特定的顺序，因为每一步都依赖数据库连接仍然存活：

1. **先删表。** 表包含数据且可能引用自定义类型。删除它们即可消除依赖。
2. **删除自定义类型。** 有些数据库（尤其是 PostgreSQL）允许用户自定义类型，如 ENUM 或 ARRAY。这些必须在连接关闭之前删除，因为类型系统是连接状态的一部分。
3. **关闭游标。** 未关闭的游标可能导致资源泄漏，或在某些驱动中迭代时抛出 `RuntimeError`。
4. **最后断开连接。** 连接一旦关闭，就无法再对它执行任何操作。

常见的错误是在清理之前断开连接。连接已经消失，DROP TABLE 语句要么静默失败，要么抛出的错误被测试框架吞掉。测试看起来通过了，但数据库里不断积累陈旧表，直到下一次测试运行碰到"table already exists"错误。

```python
def teardown(self):
    try:
        # Correct order: clean up while connected
        for table in self.tables:
            self.connection.execute(f"DROP TABLE IF EXISTS {table}")
        # Drop custom types if your database uses them
        # Close cursors
    finally:
        # Disconnect last
        self.connection.disconnect()
```

### 常见的 Provider 问题

除了清理顺序，不同数据库的 provider 还面临各自的挑战：

**MySQL 的异步游标问题。** 使用异步 MySQL 后端时，断开连接前未关闭游标可能触发 `RuntimeError: Set changed size during iteration`，因为驱动内部用于跟踪活动游标的弱集合在清理过程中被修改。

**PostgreSQL 的自定义类型。** PostgreSQL 允许在数据库层定义 ENUM 类型、ARRAY 类型及其他自定义类型。如果测试创建了自定义类型，provider 必须在 teardown 中删除它——且必须在引用它的表之前删除。

**数据污染。** 如果测试插入了数据而 provider 没有清理，后续依赖特定数据状态的测试会出现不可预测的失败。这类问题尤其隐蔽，因为失败看起来是不确定的——取决于测试执行顺序。

## 编写 Provider

典型的 provider 模块如下：

```python
class MyBackendProvider:
    def setup(self):
        """Create schema and configure models for testing."""
        self.connection = self._create_connection()
        self.connection.connect()
        self._create_tables()
        self._configure_models()

    def teardown(self):
        """Clean up in the correct order."""
        try:
            for table in self.tables:
                self.connection.execute(f"DROP TABLE IF EXISTS {table}")
        finally:
            self.connection.disconnect()

    def _create_connection(self):
        """Create a connection to the test database."""
        from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
        from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig
        config = MySQLConnectionConfig(
            host=os.environ.get('MYSQL_HOST', 'localhost'),
            database=os.environ.get('MYSQL_DATABASE', 'test'),
            username=os.environ.get('MYSQL_USER', 'root'),
            password=os.environ.get('MYSQL_PASSWORD', ''),
        )
        return MySQLBackend(config)

    def _create_tables(self):
        """Create the test schema."""
        self.connection.execute("CREATE TABLE IF NOT EXISTS users (...)")
        self.connection.execute("CREATE TABLE IF NOT EXISTS posts (...)")

    def _configure_models(self):
        """Point test models at this backend."""
        from tests.providers.basic import User, Post
        User.configure(self.connection.config, MySQLBackend)
        Post.__backend__ = User.backend()
```

确切的表结构和模型配置取决于你要运行的测试用例。`python-activerecord-testsuite` 的文档描述了每个功能测试期望的表和模型。

## 另请参阅

- [后端测试指南](backend_testing.md) —— 三层测试策略
- [python-activerecord-testsuite](../../../../python-activerecord-testsuite/docs/en_US/README.md) —— 测试套件结构与功能测试
