# Code Style and Conventions

## Overview

This document defines the coding standards and conventions for the rhosocial-activerecord project. All contributions must follow these guidelines to maintain consistency and quality.

## Python Version and Standards

### Target Python Version
- **Minimum**: Python 3.8
- **Type Hints**: Use Python 3.8+ compatible syntax
- **Features**: Avoid features only available in Python 3.9+ unless conditionally imported

### PEP Compliance
- **PEP 8**: Follow with modifications noted below
- **PEP 440**: Version numbering format
- **PEP 484**: Type hints
- **PEP 526**: Variable annotations

## Code Formatting

### Tools Configuration

```toml
# pyproject.toml settings
[tool.black]
line-length = 100
target-version = ["py38"]
include = '\.pyi?$'

[tool.isort]
profile = "black"
multi_line_output = 3
line_length = 100

[tool.ruff]
line-length = 120
target-version = "py38"

[tool.ruff.lint]
select = ["E", "F", "B"]
ignore = ["B024"]
```

> **Note**: The project uses **line length 120** for `ruff` (see `pyproject.toml`). The
> `[tool.black]` / `[tool.isort]` configuration uses 100. When these conflict on formatting,
> follow the `ruff format` conventions used by the project's tooling.

### Import Organization

```python
# Standard library imports
import os
import sys
from typing import Any, Dict, List, Optional

# Third-party imports (minimal - primarily Pydantic)
import pytest  # Only in tests
from pydantic import BaseModel, Field

# Note: No ORM imports (no SQLAlchemy, Django ORM, etc.)
# This project is a standalone implementation

# Local application imports
from rhosocial.activerecord.model import ActiveRecord
from rhosocial.activerecord.backend.base import StorageBackend

# Relative imports (within same package)
from .base import BaseActiveRecord
from ..interface import IActiveRecord
```

### Line Length and Wrapping

- Maximum line length: 120 characters (ruff `line-length = 120`; black formats to 100, but 100 is not the limit)
- Wrap long lines using parentheses:

```python
result = (
    very_long_function_name(
        argument_one, argument_two,
        argument_three, argument_four
    )
    .chain_method()
    .another_method()
)
```

## Naming Conventions

### General Rules

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `ActiveRecord`, `StorageBackend` |
| Functions | snake_case | `find_by_id`, `save_record` |
| Variables | snake_case | `user_name`, `is_valid` |
| Constants | UPPER_SNAKE_CASE | `MAX_RETRIES`, `DEFAULT_TIMEOUT` |
| Private | Leading underscore | `_internal_method`, `_private_var` |
| Protected | Single underscore | `_protected_method` |
| Magic | Double underscore | `__table_name__`, `__primary_key__` |

### Sync/Async Function Signature Naming Rules

**CRITICAL**: For functions that need to distinguish between synchronous and asynchronous versions (e.g., I/O operations), the naming convention is strictly defined:

1. **Method names must be IDENTICAL** - No `_async` suffix or similar distinctions
2. **Only the `async`/`await` keywords differ** - Everything else in the signature must match
3. **This applies to**: 
   - Method names
   - Parameter names and types
   - Return type annotations (except `async` methods return `Coroutine`)

```python
# CORRECT: Sync/Async methods with identical names
class StorageBackend:
    def connect(self) -> None:
        """Establish connection to database."""
        pass
    
    def execute(self, sql: str, params: Optional[Tuple] = None) -> QueryResult:
        """Execute a SQL query."""
        pass

class AsyncStorageBackend:
    async def connect(self) -> None:
        """Establish connection to database asynchronously."""
        pass
    
    async def execute(self, sql: str, params: Optional[Tuple] = None) -> QueryResult:
        """Execute a SQL query asynchronously."""
        pass

# WRONG: Do NOT use _async suffix
class BadExample:
    async def connect_async(self):  # ❌ WRONG
        pass
    
    async def execute_async(self, sql: str):  # ❌ WRONG
        pass
```

**Rationale**: This convention ensures that sync and async APIs are strictly equivalent, making it easier for users to switch between them without learning different method names. The only difference users need to be aware of is the `async`/`await` keywords.

### Special Naming Patterns

```python
# Type variables
T = TypeVar('T')
ModelT = TypeVar('ModelT', bound='IActiveRecord')

# Query-related names
# Use placeholder expressions for where clauses
# NOTE: where() is called on the query builder returned by Model.query(), NOT on the model class
User.query().where("age >= ?", (18,)) # age >= 18
User.query().where("name LIKE ?", ('%john%',))  # name LIKE '%john%'

# Class attributes
class User(ActiveRecord):
    @classmethod
    def table_name(cls):
        return "users"  # Magic attribute

    @classmethod
    def primary_key(cls):
        return "id"     # Magic attribute

    _relations = {}            # Protected class attribute
    
# Instance attributes
self._dirty_fields = set()    # Protected instance attribute
self._is_from_db = False      # Protected flag
```

## Type Annotations

### Basic Types

```python
from typing import Any, Dict, List, Optional, Union, Tuple, Set

def process_data(
    data: Dict[str, Any],
    fields: Optional[List[str]] = None,
    validate: bool = True
) -> Tuple[bool, Optional[str]]:
    """Process data with optional field filtering."""
    pass
```

### Generic Types

```python
from typing import TypeVar, Generic, Type

T = TypeVar('T')
ModelT = TypeVar('ModelT', bound='IActiveRecord')

class QueryBuilder(Generic[ModelT]):
    def __init__(self, model_class: Type[ModelT]) -> None:
        self.model_class = model_class
    
    def where(self, **conditions) -> 'QueryBuilder[ModelT]':
        return self
```

### Protocol Types

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class Persistable(Protocol):
    def save(self) -> bool: ...
    def delete(self) -> bool: ...
    
def persist_object(obj: Persistable) -> None:
    obj.save()
```

## Documentation Standards

### Module Documentation

```python
# src/rhosocial/activerecord/backend/base.py
"""
Storage backend abstract base class.

This module defines the core interface that all database backends must implement.
It provides abstract methods for:
- Connection management
- CRUD operations
- Transaction handling
- Query execution
"""
```

### Class Documentation

```python
class StorageBackend(ABC):
    """Abstract base class for storage backends.
    
    This class defines the interface that all database backend implementations
    must follow. It provides abstract methods for database operations and
    connection management.
    
    Attributes:
        connection_config: Database connection configuration
        logger: Optional logger instance for debugging
        _connection: Internal database connection object
    
    Example:
        >>> backend = SQLiteBackend(config)
        >>> backend.connect()
        >>> result = backend.execute("SELECT * FROM users")
        >>> backend.disconnect()
    """
```

### Method Documentation

```python
def execute(
    self,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    returning: bool = False
) -> QueryResult:
    """Execute a SQL query with optional parameters.
    
    Args:
        sql: SQL query string with placeholders
        params: Dictionary of parameter values
        returning: Whether to use RETURNING clause
    
    Returns:
        QueryResult containing affected rows and returned data
    
    Raises:
        DatabaseError: If query execution fails
        ValidationError: If parameters are invalid
        
    Example:
        >>> result = backend.execute(
        ...     "INSERT INTO users (name) VALUES (?)",
        ...     {"name": "John"}
        ... )
    """
```

## Code Organization

### File Structure

```python
# Standard file header
# src/rhosocial/activerecord/module/submodule.py
"""Module description."""

# Imports (grouped and sorted)
import standard_library
from typing import annotations

import third_party

from rhosocial.activerecord.model import ActiveRecord
from . import relative

# Constants
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3

# Type definitions
UserDict = Dict[str, Any]

# Classes (main content)
class MainClass:
    pass

# Functions
def utility_function():
    pass

# Module initialization (if needed)
__all__ = ['MainClass', 'utility_function']
```

#### Grouping Functionalities and File Splitting
- If a single file contains several functionalities and the file is not long, it is recommended to group and arrange these functionalities together, and add section comments (e.g., `# region ... # endregion`).
- If the file is too long, e.g., over 1000 lines, and a single group also exceeds 400 lines, it is recommended to split it into separate files under a directory package.

### Class Organization

```python
class ActiveRecord(BaseModel):
    """Class documentation."""
    
    # Class variables
    __table_name__: ClassVar[str]
    __primary_key__: ClassVar[str] = 'id'
    
    # Instance attributes (with type hints)
    _dirty_fields: Set[str]
    _original_values: Dict[str, Any]
    
    # Initialization
    def __init__(self, **data):
        super().__init__(**data)
        self._dirty_fields = set()
    
    # Properties
    @property
    def is_dirty(self) -> bool:
        return bool(self._dirty_fields)
    
    # Public methods
    def save(self) -> bool:
        pass
    
    # Protected methods
    def _validate(self) -> None:
        pass
    
    # Private methods
    def __track_change(self, field: str) -> None:
        pass
    
    # Class methods
    @classmethod
    def find(cls, id: Any) -> Optional['ActiveRecord']:
        pass
    
    # Static methods
    @staticmethod
    def generate_uuid() -> str:
        pass
    
    # Special methods
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self.id})"
```

## Error Handling

### Exception Design

```python
# Define specific exceptions
class DatabaseError(Exception):
    """Base exception for database operations."""
    pass

class RecordNotFound(DatabaseError):
    """Raised when a record cannot be found."""
    pass

# Use appropriate exception
def find_by_id(cls, id: Any) -> 'Model':
    result = cls.backend.fetch_one(...)
    if not result:
        raise RecordNotFound(f"No {cls.__name__} with id={id}")
    return cls(**result)
```

### Error Messages

```python
# Good: Specific and actionable
raise ValueError(f"Invalid age: {age}. Must be between 0 and 150.")

# Bad: Vague
raise ValueError("Invalid input")

# Include context
raise DatabaseError(
    f"Failed to connect to {config.database} at {config.host}:{config.port}"
)
```

## Testing Code Style

### Test Organization

```python
# tests/rhosocial/activerecord_test/module/test_feature.py
"""Test module for specific feature."""

import pytest
from rhosocial.activerecord.model import ActiveRecord

# Fixtures at top
@pytest.fixture
def sample_model():
    return ActiveRecord(name="test")

# Test classes for organization
class TestCRUDOperations:
    """Test CRUD functionality."""
    
    def test_create(self, sample_model):
        """Test record creation."""
        assert sample_model.save()
    
    def test_read(self, sample_model):
        """Test record retrieval."""
        pass

# Standalone tests for simple cases
def test_connection_timeout():
    """Test connection timeout handling."""
    pass
```

### Test Naming

```python
# Test method names should be descriptive
def test_save_with_valid_data_returns_true():
    pass

def test_save_with_invalid_email_raises_validation_error():
    pass

# Use parametrize for multiple scenarios
@pytest.mark.parametrize("age,expected", [
    (0, True),
    (150, True),
    (-1, False),
    (151, False),
])
def test_age_validation(age, expected):
    pass
```

## Comments and Code Clarity

### When to Comment

```python
# Good: Explain WHY, not WHAT
# Use version-specific feature only if available
if sys.version_info >= (3, 9):
    # dict merge operator available in Python 3.9+
    result = dict1 | dict2
else:
    result = {**dict1, **dict2}

# Good: Complex algorithm explanation
# Using binary search for performance with sorted data
# Time complexity: O(log n)
def find_in_sorted(items, target):
    pass

# Bad: Obvious comment
# Increment counter by 1
counter += 1
```

### Code Self-Documentation

```python
# Use descriptive names instead of comments
# Bad
d = (end - start).days  # days between dates

# Good
days_between_dates = (end_date - start_date).days

# Extract complex conditions
# Bad
if user.age >= 18 and user.country == "US" and user.verified:
    pass

# Good
is_eligible_us_adult = (
    user.age >= 18 
    and user.country == "US" 
    and user.verified
)
if is_eligible_us_adult:
    pass
```

## Performance Considerations

### Efficient Patterns

```python
# Use generators for large datasets
def process_records(cls):
    for record in cls.iterate():  # Generator
        yield process(record)

# Cache expensive computations
@property
def column_types(self):
    if self.__column_types_cache__ is None:
        self.__column_types_cache__ = self._compute_types()
    return self.__column_types_cache__

# Batch operations
def save_many(cls, records: List['Model']) -> int:
    # Single query instead of N queries
    return cls.backend.insert_many(records)
```

## Security Practices

### SQL Injection Prevention

```python
# Always use parameterized queries
# Good
backend.execute(
    "SELECT * FROM users WHERE id = ?",
    {"id": user_id}
)

# Bad - NEVER do this
backend.execute(f"SELECT * FROM users WHERE id = {user_id}")
```

### Sensitive Data

```python
# Never log sensitive information
def connect(self, password: str):
    # Bad
    logger.debug(f"Connecting with password: {password}")
    
    # Good
    logger.debug("Attempting database connection")
    
# Use __repr__ carefully
def __repr__(self):
    # Don't include sensitive fields
    return f"User(id={self.id}, username={self.username})"
    # Not: f"User(id={self.id}, password={self.password})"
```

## Common Patterns

### Builder Pattern

```python
class QueryBuilder:
    def where(self, **conditions) -> 'QueryBuilder':
        self.conditions.update(conditions)
        return self
    
    def order_by(self, field: str) -> 'QueryBuilder':
        self.order = field
        return self
    
    def limit(self, n: int) -> 'QueryBuilder':
        self.limit_value = n
        return self
```

### Context Managers

```python
@contextmanager
def transaction(backend: StorageBackend):
    """Database transaction context manager."""
    backend.begin()
    try:
        yield backend
        backend.commit()
    except Exception:
        backend.rollback()
        raise
```

### Mixin Classes

```python
# TimestampMixin declares NO fields: it hooks
# ModelEvent.BEFORE_INSERT / BEFORE_UPDATE and requires the model to
# declare the fields itself, named per __created_at_field__ /
# __updated_at_field__. Use DefaultTimestampMixin to get them declared
# for you. There is no before_save() hook -- lifecycle is registered
# with instance.on(ModelEvent.X, handler).
```

## Expression-Dialect System Coding Standards

> The full architecture, module layout, protocol/mixin table, and "how to add a protocol"
> workflow live in the **`dev-backend-reuse-override`** skill. Coding-relevant rules summarized here:

- All expression classes inherit from `BaseExpression` (`SQLValueExpression` for values,
  `SQLPredicate` for predicates); use mixins (`ArithmeticMixin`, `ComparisonMixin`, ...) for
  operator support.
- Implement `ToSQLProtocol.to_sql()` returning `SQLQueryAndParams` (SQL string + params tuple).
- **Never** concatenate SQL strings in expression classes — delegate all formatting to
  `self.dialect.format_*()`.
- Expressions are stateless and pure; no hidden behaviors or automatic operations.
- Dialect classes inherit `SQLDialectBase`, implement all abstract methods + `format_*` methods,
  handle identifier quoting and parameter binding, and include database/version-specific logic.
- Module organization: `bases.py`, `core.py`, `mixins.py`, `operators.py`, `predicates.py`,
  `query_parts.py`, `statements/` (dir pkg), `functions/` (dir pkg), `aggregates.py`,
  `advanced_functions.py`, `query_sources.py`, `graph.py`, plus `collation.py`, `datetime.py`,
  `serialization.py`, `transaction.py`, `introspection.py`, `xml.py`, `types/`.

## Code Review Checklist

- [ ] Path comment at file start matches actual location
- [ ] All functions/classes have docstrings
- [ ] Type hints on all function signatures
- [ ] No line exceeds 120 characters
- [ ] Imports sorted and grouped correctly
- [ ] No commented-out code
- [ ] Exception messages are informative
- [ ] Test coverage for new code
- [ ] Security considerations addressed
- [ ] Performance implications considered
- [ ] Expression classes properly delegate to dialect
- [ ] Dialect methods handle formatting correctly
- [ ] Expression-dialect separation maintained
- [ ] Expression system module organization followed

### RawSQL / RawSQLPredicate：显式边界，内部禁用

`RawSQL` 与 `RawSQLPredicate` 是两个**不安全的转义口**：调用方担保的 SQL 文本会被原样嵌入，
绕过类型化表达式、能力门与序列化往返。它们保留为**显式的用户边界能力**，但库内部不得把它们
当实现细节使用。

#### 允许保留

- 两个类本身的定义（`backend/expression/operators/operators.py`）；
- 专门测试它们的测试，以及文档中介绍它们的章节——这些文档必须明确写出**不安全、谨慎使用、
  优先类型化表达式**；
- 公开导出与使其可渲染的 formatter；
- 为兼容字符串参数而保留的 `where()` / `having()` / JOIN `on` 字符串重载；这些入口的
  docstring/注释必须说明其不安全性与使用限制；
- 接受用户传入这两个类的 API（数据类型、查询谓词等）——**不拒绝**此类入参，不新增
  `isinstance` 拒绝检查，不收窄公开签名。

#### 禁止

库内部任何**自己硬编码**或**把这两个类当实现细节**的场景，包括：工厂拼装函数调用、
`COUNT(*)` / `RETURNING *` 的星号、CTE/集合运算的包装、DDL 默认值与生成列、
strict 守卫点名类名，以及用它们作为测试夹具去测试其它功能、在文档里用它们演示其它特性。
一律改为已有的类型化节点；缺节点则新增节点 + `format_*` + 能力门。

#### 安全要求

- 保留的字符串重载只做占位符转换，**绝不把用户输入拼进 SQL 结构**；值通过独立 params 绑定。
- 任何保留的公开入口都必须有清晰的警示注释：该接口不安全、仅在类型化表达式无法表达时使用。
- 向这些类新增功能前，先评估能否用类型化节点 + dialect formatter 覆盖实现。

#### 验收口径

以「保留清单逐项在、其余不在」为准。`rg` 仅作辅助核对，且必须排除自身测试、介绍文档、
规则文件与本地 plan 记录；不要以字面命中数为唯一真理。

### Source-level bans in `src/`

These are enforced in `tests/rhosocial/activerecord_test/feature/rules/backend/`
(full statement and rationale in `architecture.md` §11). Shared bans (`re`,
string-SQL manipulation, reflection) are testsuite-owned, with fixtures supplying
core's and the active backend's source roots, and bridged into core. Purely
structural core rules (bare switches, expression namespaces, formatter/kind
bijection and signature) are real tests in core — backends trust core for them.
Backend-specific rules stay testsuite-owned.

- `import re` is forbidden anywhere under `src/` (`test_no_regex_in_src`). This is
  distinct from §10's ban on regex-scanning generated SQL: one bans the module,
  the other bans the act of reading SQL as text.
- Backend source must not construct `RawSQL`/`RawSQLPredicate` from user data
  (`test_no_raw_sql_in_src`); this is rule 2 above applied to the backend layer.
- Formatters only concatenate — they never inspect or rewrite generated SQL
  (`test_no_string_sql_manipulation_in_formatters`).
- The expression layer must not use `getattr`/`setattr`/`hasattr`/`delattr` to
  discover fields or methods (`test_no_reflection_in_expression_layer`).
- Kinds and registry entries must not be resolved by string-suffix matching
  (backend structural audits).
- Core expressions live in `backend.expression`; a backend's own live in
  `backend.impl.<name>.expression`, with prefixed names that cannot collide with
  core (`test_expression_namespaces`, `test_backend_expression_naming`; §3.1 / §3.2).
- A formatter declares exactly `(self, expr)` and returns a required, non-Optional
  `(sql, params)`; one kind, one formatter. The bijection is checked on
  instantiated dialects (`test_formatter_bijection_and_signature`; §5).