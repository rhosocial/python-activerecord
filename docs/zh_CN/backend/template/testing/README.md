# 测试

本节介绍 {backend} 后端的测试。

## 内容

- [测试配置](configuration.md)：{database} 特有的测试设置
- [本地测试](local.md)：基于 Docker 的本地测试环境

## 测试原则

### 同步/异步对等

所有涉及 IO 操作的后端都必须为等价场景准备**成对的同步与异步测试**：

```python
# Sync test
def test_create_user():
    user = User(name="Alice").create()
    assert user.id is not None

# Async test — same logic, async API
async def test_async_create_user():
    user = await AsyncUser(name="Alice").create()
    assert user.id is not None
```

如果后端只支持同步或只支持异步，则只需准备对应的测试。

### 表达式类——无 IO

表达式测试不涉及数据库 IO——它们只构造 SQL 并验证生成的 SQL：

```python
def test_expression_sql():
    expr = Eq(User.name, "Alice")
    assert expr.to_sql() == "`name` = %s"
    assert expr.params == ["Alice"]
```

表达式测试不需要异步对应版本。

### ActiveRecord 测试——使用 Testsuite

ActiveRecord 功能测试（模型 CRUD、关联、查询）使用 **testsuite**：

```
python-activerecord-testsuite/
└── src/rhosocial/activerecord/testsuite/feature/
    ├── basic/      # Level 1 — must pass first
    ├── relation/   # Level 1 — must pass first
    ├── query/      # Level 1 — must pass first
    ├── events/     # Level 2 — extended behaviors
    ├── mixins/     # Level 2
    ├── interface/  # Level 2
    └── examples/   # Level 2
```

每个后端提供 **provider 实现**，把测试接到自己的数据库上。测试逻辑是共享的，只有 provider 层因后端而异。

**运行 testsuite 测试：**

```bash
cd python-activerecord-{backend}
PYTHONPATH=tests .venv3.14-ubuntu26.04/bin/pytest \
    ../python-activerecord-testsuite/src/rhosocial/activerecord/testsuite/feature/relation/
```

**Provider 职责：** 见[核心 Testsuite Provider 指南](../../../testing/provider_guide.md)。

### 测试类别汇总

| 测试对象 | 方式 | IO？ | 异步？ |
|-------------|----------|-----|--------|
| 表达式类（方言 SQL 生成） | 单元测试，无数据库 | 否 | 否 |
| 类型适配器（类型转换） | 单元测试，无数据库 | 否 | 否 |
| 命名功能（连接、表达式、过程、迁移） | 后端 CLI 脚本 | 是 | 若支持 |
| ActiveRecord 功能（CRUD、关联、查询） | Testsuite + provider | 是 | 是 |
| 后端特有功能（独有类型、语法） | 项目专属测试 | 是 | 是 |

## Provider 职责

Provider 实现的编写指南见[核心 Testsuite Provider 指南](../../../testing/provider_guide.md)。

## 通用测试策略

DummyBackend 的用法与三层测试策略见[核心后端测试指南](../../../testing/backend_testing.md)。

## 另请参阅

- [核心后端测试指南](../../../testing/backend_testing.md)
- [核心 Testsuite Provider 指南](../../../testing/provider_guide.md)
