# 后端测试指南

后端项目通常需要在三个不同层次上验证代码正确性，每一层都在执行速度与真实度之间权衡。理解何时使用哪一层，有助于写出既快速又全面的测试。

## 单元测试：DummyBackend

大多数业务逻辑——查询构造、字段表达式生成、校验规则——并不需要真实数据库。rhosocial-activerecord 内置 `DummyBackend`，它是所有模型的默认后端，永远不需要配置。

在未配置任何后端的模型上构造查询时，会自动使用 `DummyBackend`。你可以在任何时候调用 `to_sql()`，得到将要发送给数据库的确切 SQL 字符串和参数元组。这让单元测试极快——完全没有 I/O——适合在无法提供数据库服务的 CI 流水线中运行。

```python
from rhosocial.activerecord.model import ActiveRecord

class User(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "users"

    id: int
    username: str
    email: str

# No configuration needed — DummyBackend is the default

def test_user_query_generation():
    query = User.query().where(User.c.username == "alice")
    sql, params = query.to_sql()

    assert 'WHERE "users"."username" = ?' in sql
    assert params == ("alice",)
```

局限也很明显：无法执行查询。在默认 DummyBackend 的模型上调用 `find()`、`save()` 或 `all()` 会抛出 `DatabaseError: No backend configured`。涉及真实数据库操作的代码需要下一层。

## 集成测试：SQLite 后端

当测试需要验证 INSERT、SELECT、UPDATE、DELETE 确实工作，或需要测试事务行为、关系加载、复杂查询执行时，用内存数据库显式配置 SQLite 后端。

这是你第一次调用 `configure()` 的层次。与 DummyBackend 不同，SQLite 需要一步配置，因为它要知道在哪里查找（或创建）数据库。

```python
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig

config = SQLiteConnectionConfig(database=':memory:')
User.configure(config, SQLiteBackend)

# Now you can actually execute operations
user = User(username='alice', email='alice@example.com')
user.save()
assert user.id is not None

loaded = User.query().where(User.c.username == 'alice').one()
assert loaded.email == 'alice@example.com'
```

SQLite 内存数据库在每个测试中创建和销毁，不存在跨测试污染。它们完全在内存中运行，对大多数集成测试套件来说足够快。

代价是 SQLite 在若干重要方面与 MySQL 或 PostgreSQL 行为不同：它使用文件级锁而非行级锁，不支持 `FOR UPDATE`，内置函数集合不同，数据类型的严格程度也不同。在 SQLite 上通过的测试在目标数据库上仍可能失败。

## 端到端测试：目标后端

端到端测试针对生产部署的真实数据库运行完整栈。这里才能发现真实世界的问题：连接超时行为、死锁检测、字符集处理以及数据库特有的 SQL 方言差异。

```python
import os
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig

config = MySQLConnectionConfig(
    host=os.environ.get('MYSQL_HOST', 'localhost'),
    port=int(os.environ.get('MYSQL_PORT', 3306)),
    database=os.environ.get('MYSQL_DATABASE', 'test'),
    username=os.environ.get('MYSQL_USER', 'root'),
    password=os.environ.get('MYSQL_PASSWORD', ''),
)
User.configure(config, MySQLBackend)
```

端到端测试更慢且需要运行中的数据库，因此通常运行频率更低——发版前、夜间构建，或在调查生产问题时按需运行。`python-activerecord-testsuite` 提供每个后端都必须通过的标准功能测试集，确保各数据库之间行为一致。

## 各层测什么

没有硬性规则，但有一个实用准则：

- **DummyBackend**（无需配置）：任何构造 SQL 但不执行它的逻辑——字段表达式、查询构造、校验钩子、序列化逻辑。
- **SQLite**（显式配置）：任何执行查询但不依赖数据库特有行为的逻辑——基本 CRUD、关系加载、事务边界、模型生命周期事件。
- **目标后端**（显式配置）：任何依赖数据库特有行为的逻辑——死锁处理、字符集排序、类型转换差异、并发特性、后端特有的 SQL 扩展。

实践中，大多数测试套件为了速度把精力集中在 SQLite 层，开发中用 DummyBackend 快速反馈，在 CI 或发布前运行目标后端测试。

## 另请参阅

- [核心测试策略](strategies.md) —— 更深入地讨论各层该测什么
- [Dummy Backend](dummy.md) —— DummyBackend 的详细行为与局限
- [Testsuite Provider 指南](provider_guide.md) —— 如何为标准测试套件实现 provider
