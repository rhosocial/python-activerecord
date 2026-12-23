# 自定义数据类型

## 概述

rhosocial-activerecord 的类型系统是可扩展的。你可以为数据库特有的列类型创建自定义 DataType 子类，以覆盖核心类型层级未包含的类型。

**关键原则**：DataType 就是表达式。它们继承自 `BaseExpression`，遵循相同的委托模式——`to_sql()` 委托给方言的 `format_data_type()` 方法。这意味着 DataType 与其他表达式一样，享有相同的可扩展性、序列化支持与方言委托能力。

## DataType 基类

所有数据类型都继承自 `rhosocial.activerecord.backend.expression.types._base` 中的 `DataType`。DataType 实例是**值对象**——同一类型的两个实例无论绑定哪个方言都相等。

生命周期：**声明 → 绑定 → 渲染**（绑定是逐节点的，与所有表达式一样）

1. **声明** —— 不带方言构造（模型字段声明、迁移）。省略方言时，其余参数必须**按关键字**传入（位置参数会落到方言槽位）
2. **绑定** —— 逐节点附加方言：作为约定的第一个构造参数传入，或稍后通过 `dialect` 属性设置（setter **只影响本节点**——不传播）。后端的内省类型解析器（如 `SQLiteTypeParser`）也返回已绑定的实例
3. **渲染** —— `to_sql()` **不接受参数**；它读取节点自身绑定的方言并委托给 `dialect.format_data_type(self)`。渲染未绑定的节点会抛出 `ValueError`（"... has no dialect bound ..."）

## 创建简单的 DataType

对于无参数的类型：

```python
from rhosocial.activerecord.backend.expression.types._base import DataType


class MyCustomGeoType(DataType):
    """Custom geographic type."""
    name = "my_geo"  # generic name — the dispatch key (backend-prefixed, see below)
    pass
```

## 创建带参数的 DataType

对于接受参数（如精度、长度等）的类型：

```python
from rhosocial.activerecord.backend.expression.types._base import DataType
from typing import Optional


class MySQLVectorType(DataType):
    """MySQL VECTOR(n) -- MySQL 9.0+."""
    name = "mysql_vector"

    dim: int

    def __init__(self, dialect=None, *, dim: int):
        super().__init__(dialect)
        self.dim = dim

    #: The attributes that make two of these different columns. Read by
    #: ``__eq__``, ``__hash__`` and ``repr`` -- declare it, do not override a
    #: method to compute it.
    PARAMETERS = ("dim",)
```

**重要**：**不要**手写 `__eq__`/`__hash__`，也不要通过重写方法来计算身份。`DataType` 基类提供统一的值对象语义：相等性比较类常量 `PARAMETERS` 中列出的属性，哈希涵盖类型的类外加这些同样的属性。已绑定的方言被两者忽略。声明 `PARAMETERS` 后基类的比较才能看到你的逻辑内容——并确保它列出了区分两个实例的*全部*内容，因为被省略的部分对 `==` 不可见。

有一个字段刻意**不**参与身份判断：`spelling`。它表示实例如何书写，而不是它是什么。无论用哪个词创建，同一列内省出来都是 `character varying(30)`，如果计入拼写，每个内省出的类型都会与自己的声明不相等。拼写仍会进入渲染的 SQL，也仍能通过 `get_params()` 往返。

数据类型上没有"后端特有选项"的袋子。你的类型在概念自身参数之外需要的一切，都是类上的**声明字段**，并在 `PARAMETERS` 中列出。

后端定义的类型还必须声明**带后端前缀**的通用 `name`（如 `mysql_vector`）——前缀在类定义时强制检查，使分派键在各后端之间保持隔离。

## 扩展核心类型

从核心类型派生，是后端表达"这个就是那个概念，只是用我的方式存储"的方式，也正是它让 `isinstance(col.data_type, IntegerType)` 对后端自己的整型列成立。**只要存在核心类就继承它**；只有当概念确实是后端独有时才直接基于 `DataType`，并在 docstring 中说明理由。

继承只表示身份——"这个类*就是*那个 SQL 类型"——而不是某个家族的成员关系，并且继承链保持线性（不允许多重继承，不允许菱形边）。

很多时候你根本不需要子类。对于已有概念的有符号性变体，使用概念已有的参数：

```python
from rhosocial.activerecord.backend.expression.types import IntegerType

IntegerType(unsigned=True)    # UNSIGNED INTEGER — same class, one flag
```

四个核心整型类之所以接受 `unsigned: bool`，正是为了避免"有符号 vs 无符号"变成每个后端一个类。相反，宽度*是*一个类（`TinyIntType` … `BigIntType`），因为线性继承链无法容纳（宽度 × 有符号性）的网格。

如果你确实需要子类——后端的存储方式不同，而不仅仅是拼写不同：

```python
from rhosocial.activerecord.backend.expression.types import IntegerType


class MySQLUnsignedIntType(IntegerType):
    """MySQL ``INT UNSIGNED``.

    The same concept as ``INTEGER`` with a different range, so it derives from
    the core class rather than sitting on ``DataType``. It re-declares
    ``PARAMETERS`` so ``unsigned`` still participates in ``==`` and ``hash`` —
    inheriting the base's declaration without naming the field would make two
    different ranges compare equal.
    """
    name = "mysql_int_unsigned"

    def __init__(self, dialect=None, *, unsigned: bool = True):
        super().__init__(dialect, unsigned=unsigned)

    PARAMETERS = ("unsigned",)
```

不再有 `synonyms()` 类方法，也没有 `is_equivalent()` 方法。概念的同义词是概念自身类上的一个*拼写*，因此永远不会出现第二个类让 `==` 产生分歧——拼写机制见[类型](../../expression/types.md)。

如果你的概念有多种合法的书写形式，请扩展该类的 `SPELLINGS` 而不是新增类，并在格式化器中检查拼写：不写 `CLOB` 的方言应当报错，而不是静默输出别的东西。概念的默认拼写（第一项）必须始终可以渲染。

## 注册类型格式化器

这里**没有类型注册表**。方言支持的类型面**就是**它的命名家族方法集合，严格一一对应：

- `format_data_type_<name>(data_type)` —— 渲染通用 `name` 为 `<name>` 的类型
- `supports_data_type_<name>() -> bool` —— 如实声明是否支持 `<name>`

`format_data_type(data_type)` 按实例的 `name` 分派到对应的家族成员，不存在成员时抛出 `TypeError`（诚实的"不支持"信号）：

```python
class MyTypeSupportMixin:
    """Adds type formatting for custom types (compose into your dialect)."""

    def format_data_type_mysql_vector(self, data_type: MySQLVectorType):
        return f"VECTOR({data_type.dim})", ()

    def supports_data_type_mysql_vector(self) -> bool:
        return True

    def format_data_type_mysql_int_unsigned(self, data_type: MySQLUnsignedIntType):
        return "INT UNSIGNED", ()

    def supports_data_type_mysql_int_unsigned(self) -> bool:
        return True
```

然后把这个 mixin 组合进你的方言：

```python
class MyCustomDialect(PostgresDialect, MyTypeSupportMixin):
    pass
```

命名家族方法**就是**注册：`dialect.format_data_type()` 按类型的通用名路由到 `format_data_type_<name>`，`supports_data_type_<name>()` 探针声明支持（保持 1:1 纪律：每个格式化器一个探针）。没有聚合的支持类型映射；后端通过添加自己的带命名空间成员 `format_data_type_<backend>_*` / `supports_data_type_<backend>_*` 来扩展家族。

## 在模型中使用自定义类型

### 直接声明字段

```python
class Product(ActiveRecord):
    embedding: list  # Will use the backend's array/VECTOR type

    @classmethod
    def table_name(cls) -> str:
        return 'products'
```

### 使用 UseSqlType 显式标注类型

如需更多控制，使用 `UseSqlType` 指定确切的 SQL 类型：

```python
from rhosocial.activerecord.base.fields import UseSqlType

class Product(ActiveRecord):
    embedding: UseSqlType[MySQLVectorType] = UseSqlType(dim=128)

    @classmethod
    def table_name(cls) -> str:
        return 'products'
```

## 运行时检查类型支持

使用协议系统检查某个类型是否受支持：

```python
from rhosocial.activerecord.backend.dialect.protocols import JSONSupport, ArraySupport

dialect = backend.dialect

if isinstance(dialect, JSONSupport) and dialect.supports_json_type():
    # JSON type is available
    ...

if isinstance(dialect, ArraySupport) and dialect.supports_array_type():
    # Array type is available
    ...
```

## 另请参阅

- [字段类型](../backend_specific_features/field_types.md) —— 核心 DataType 层级
- [自定义类型适配器](custom_adapters.md) —— Python 到数据库值的转换
- [类型适配器](../type_adapters/README.md) —— 类型转换系统
- [核心：自定义类型](https://github.com/Rhosocial/python-activerecord/tree/main/docs/en_US/modeling/custom_types)

💡 *AI Prompt:* "如何为数据库特有的列类型添加支持？"
