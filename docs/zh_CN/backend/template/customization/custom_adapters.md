# 自定义类型适配器

## 概述

类型适配器在 Python 对象与数据库值之间转换。当内置适配器无法满足需求时，你可以为特殊数据类型创建自定义适配器。

## 适配器协议

类型适配器实现 `rhosocial.activerecord.backend.type_adapter` 中的 `SQLTypeAdapter` 协议：

```python
@runtime_checkable
class SQLTypeAdapter(Protocol):
    def to_database(self, value, target_type, options=None) -> Any: ...
    def from_database(self, value, target_type, options=None) -> Any: ...

    @property
    def supported_types(self) -> Dict[Type, Set[Type]]: ...
```

## 创建自定义适配器

为方便起见，可继承 `BaseSQLTypeAdapter`：

```python
from rhosocial.activerecord.backend.type_adapter import BaseSQLTypeAdapter


class Color:
    """A simple RGB color class."""
    def __init__(self, r: int, g: int, b: int):
        self.r = r
        self.g = g
        self.b = b

    @classmethod
    def from_hex(cls, hex_str: str) -> 'Color':
        hex_str = hex_str.lstrip('#')
        return cls(
            int(hex_str[0:2], 16),
            int(hex_str[2:4], 16),
            int(hex_str[4:6], 16),
        )

    def to_hex(self) -> str:
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"


class ColorAdapter(BaseSQLTypeAdapter):
    """Converts between Python Color objects and database hex strings."""

    def __init__(self):
        super().__init__()
        # Register: {python_type: {db_types}}
        self.register_type(Color, str)

    def _do_to_database(self, value, target_type, options):
        """Convert Color -> hex string for database storage."""
        if isinstance(value, Color):
            return value.to_hex()
        raise TypeError(f"Cannot convert {type(value).__name__} to Color")

    def _do_from_database(self, value, target_type, options):
        """Convert hex string from database -> Color."""
        if isinstance(value, str):
            return Color.from_hex(value)
        raise TypeError(f"Cannot convert {type(value).__name__} from database")
```

## 注册适配器

把适配器注册到后端的类型注册表：

```python
from rhosocial.activerecord.backend.type_registry import TypeRegistry

# Create registry (or use the backend's existing registry)
registry = TypeRegistry()

# Register: adapter, python_type, db_type
registry.register(ColorAdapter(), Color, str, allow_override=False)
```

或通过后端的 `_register_default_adapters()` 方法注册：

```python
class MyBackend(MySQLBackend):
    def _register_default_adapters(self):
        super()._register_default_adapters()
        self._type_registry.register(
            ColorAdapter(), Color, str, allow_override=False
        )
```

## 在模型中使用自定义适配器

注册之后，当字段声明为你的自定义类型时，适配器会自动生效：

```python
class Product(ActiveRecord):
    name: str
    color: Color  # Automatically uses ColorAdapter

    @classmethod
    def table_name(cls) -> str:
        return 'products'

# The adapter handles conversion transparently
product = Product(name='Widget', color=Color(255, 0, 0))
product.save()  # Color is converted to '#ff0000' for storage

loaded = Product.find_one(product.id)
print(loaded.color)  # Color(255, 0, 0) — converted back from '#ff0000'
```

## 适配器选项

适配器可以接受选项进行配置：

```python
class JsonAdapter(BaseSQLTypeAdapter):
    def _do_to_database(self, value, target_type, options):
        indent = options.get('indent', None) if options else None
        return json.dumps(value, indent=indent)

    def _do_from_database(self, value, target_type, options):
        return json.loads(value)
```

## 另请参阅

- [类型适配器](../type_adapters/README.md) —— 类型转换系统
- [自定义数据类型](custom_types.md) —— 定义新的 DataType 子类
- [类型映射](../type_adapters/mapping.md) —— 内置类型映射
- [自定义适配器](../type_adapters/custom.md) —— 更多适配器示例

💡 *AI Prompt:* "如何通过自定义序列化把 Python 对象存入数据库列？"
