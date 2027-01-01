# ActiveQuery (Model Query)

`ActiveQuery` is the most commonly used query object in `rhosocial-activerecord`, designed for querying and manipulating `ActiveRecord` models. It provides rich query capabilities by mixing in several functionality modules.

By default, `ActiveQuery` returns model instances.

This chapter also introduces the **Sync-Async Parity** principle, where `ActiveQuery` has a direct asynchronous counterpart `AsyncActiveQuery` with equivalent functionality and consistent APIs.

## Simple and Predictable Design

Our query system emphasizes simplicity and predictability:

- **Simple Loading Strategies**: Only necessary and clear loading strategies, avoiding strategy explosion problems
- **No Complex Event Systems**: Unlike systems with dozens of event types, we provide only essential lifecycle hooks
- **Explicit Control**: Users have complete control over when and how queries are executed
- **No Hidden Behaviors**: No automatic flushing or hidden database operations that users cannot control

## BaseQueryMixin (Basic Building Blocks)

Provides the basic building blocks for SQL queries.

### `select(*columns)`

Specify columns to select. If not specified, selects all columns (`SELECT *`).

*   **Usage Examples**:

```python
# Select all columns
users = User.query().all()

# Select specific columns
users = User.query().select(User.c.id, User.c.name).all()

# Use alias (as_)
users = User.query().select(User.c.name.as_("username"), User.c.email).all()
```

*   **Notes**:
    *   If only a subset of columns is selected, unselected fields in the returned model instances will be default values or `None` (depending on model definition).
    *   In strict mode, if subsequent logic relies on unselected fields, errors may occur.

### `where(condition)`

Add filtering conditions (AND logic). Supports multiple calls, each call combines conditions with AND logic.

* **Usage Examples**:

```python
# Simple condition
User.query().where(User.c.id == 1)

# Multiple calls (AND logic)
# Note: This is equivalent to a single .where(&) call below
User.query().where(User.c.age >= 18).where(User.c.is_active == True)
# Equivalent to:
User.query().where((User.c.age >= 18) & (User.c.is_active == True))

# Combined conditions (OR) - Note: Must use | operator
User.query().where((User.c.role == 'admin') | (User.c.role == 'moderator'))

# Using raw SQL string (Note: Beware of SQL injection)
# Note: Placeholder must use '?' symbol, other placeholder formats are not supported
User.query().where('status = ?', ('active',))
```

> ⚠️ **Unsafe escape hatch — use with caution.** The string form of `.where()`
> embeds caller-vouched SQL text and is retained only for backward compatibility.
> It is a **SQL-injection risk** if any value is interpolated into the string.
> Prefer typed `FieldProxy` expressions (`User.c.status == "active"`), which
> parameterize values automatically; never build a condition string from
> untrusted input.

* **Notes**:
* **Parameter Type**: `.where()` only accepts `SQLPredicate` expressions or SQL strings, **does NOT support dictionary arguments**.
* **Precedence Issue**: When using `&` (AND) and `|` (OR), **always use parentheses** around each sub-condition, as bitwise operators have higher precedence in Python.
* **Placeholder Format**: When using raw SQL strings, the placeholder **must** use `?` symbol. Other formats (e.g., `%s`, `:1`, etc.) are not supported.

### `order_by(*columns)`

Specify sort order.

* **Usage Examples**:

```python
# Single column ascending
User.query().order_by(User.c.created_at)

# Multiple columns (First by role ascending, then by age descending)
User.query().order_by(User.c.role, (User.c.age, "DESC"))
```

* **Notes**:
* **Sort Direction**: The sort direction string must be either `"ASC"` (ascending) or `"DESC"` (descending). If omitted, defaults to ascending. **Other string values are not supported** and will be passed directly to the database, potentially causing errors.
* **Index columns**: index column direction/NULL ordering is not yet a dedicated typed index-column API; use dialect-specific index DDL when you need it.
* **NULL ordering (native only, no emulation)**: Pass an `OrderByItem` or a 3-tuple `(expr, direction, nulls)` where `nulls` is `"first"`/`"last"` (or `NullsOrder`). The dialect reports native support via `supports_nulls_first_last()` and its default via `default_nulls_order(direction)`. If the dialect has no native `NULLS FIRST/LAST` syntax, the request raises `UnsupportedFeatureError` — the framework never emulates with `CASE WHEN ... IS NULL` or similar rewrites. `NULLS FIRST/LAST` is supported natively by PostgreSQL, Oracle, Snowflake, Firebird, ClickHouse, and SQLite >= 3.30.0; MySQL/MariaDB/SQL Server/BigQuery have no native syntax.

```python
from rhosocial.activerecord.backend.expression.query_parts import NullsOrder

# explicit null placement (only when the dialect supports it natively)
User.query().order_by((User.c.last_login, "DESC", NullsOrder.LAST))

# or with an OrderByItem
from rhosocial.activerecord.backend.expression import OrderByItem
User.query().order_by(OrderByItem(User.backend().dialect, User.c.last_login, "DESC", "last"))
```

### `limit(limit, offset=None)` / `offset(offset)`

Pagination query.

* **Usage Examples**:

```python
# Get first 10 records
User.query().limit(10)

# Skip first 20, take 10 (i.e., Page 3)
User.query().limit(10, offset=20)
# Or (recommended)
User.query().limit(10).offset(20)
```

* **Notes**:
* **Parameter Constraints**: `limit` **must be a positive integer** (greater than 0), and `offset` **must be a non-negative integer** (greater than or equal to 0). Passing other values (such as negative numbers, floats, strings, etc.) may result in unpredictable behavior or database errors.
* **SQLite Backend Limitation**: In SQLite backend, `OFFSET` must be used together with `LIMIT`.
```python
# Wrong: SQLite does not support OFFSET-only queries
User.query().offset(20) # Will raise ValueError

# Correct usage
User.query().limit(10).offset(20) # Recommended
User.query().limit(10, offset=20) # Or use parameter form
```

* **Notes**:
  * **SQLite Backend Limitation**: In SQLite backend, `OFFSET` must be used together with `LIMIT`. Make sure to call `.limit()` first or use the `.limit(limit, offset=offset)` parameter form.
  ```python
  # Wrong: SQLite does not support OFFSET-only queries
  User.query().offset(20)  # Will raise ValueError

  # Correct usage
  User.query().limit(10).offset(20)  # Recommended
  User.query().limit(10, offset=20)  # Or use parameter form
  ```

### `for_update(nowait=False, skip_locked=False)`

Row-level pessimistic locking for concurrent transaction scenarios. Locks selected rows within a transaction to prevent modifications by other transactions.

* **Usage Examples**:

```python
# Lock rows within a transaction
with User.transaction():
    user = User.query().where(User.c.id == 1).for_update().one()
    user.balance -= 100
    user.save()
```

* **Parameter Description**:
  * `nowait=True`: If rows are locked, immediately raise an error instead of waiting.
  * `skip_locked=True`: Skip already locked rows (useful for task queue scenarios).

* **Backend Support**:

| Backend | Support | Notes |
|---------|---------|-------|
| MySQL | ✅ | Supports all parameters |
| PostgreSQL | ✅ | Supports all parameters |
| SQLite | ❌ | Not supported, uses file-level locks |

> **Note**: The table above is for reference only. Backend capabilities may vary depending on version or configuration. Please use the `supports_for_update()` method to dynamically detect backend capabilities.

* **Capability Detection**:

Before using `for_update()`, it is recommended to check if the backend supports it:

```python
dialect = User.backend().dialect
if dialect.supports_for_update():
    user = User.query().where(User.c.id == 1).for_update().one()
else:
    # Unsupported backends like SQLite, use alternative approach
    user = User.find_one(1)
```

If `for_update()` is called on an unsupported backend without detection, an `UnsupportedFeatureError` will be raised.

* **Notes**:
  - **Must be used within a transaction**: `FOR UPDATE` has no meaning outside a transaction.
  - **Avoid deadlocks**: Locking resources in different orders across transactions may cause deadlocks.
  - **Cross-database compatibility**: When writing cross-database code, always use `supports_for_update()` for detection.

For detailed concurrency control strategies, please refer to [Concurrency Control](../performance/concurrency.md).

### `group_by(*columns)` / `having(condition)`

Group statistics.

*   **Usage Examples**:

```python
# Count users per role
# SELECT role, COUNT(*) FROM users GROUP BY role HAVING COUNT(*) > 5
User.query() \
    .select(User.c.role, func.count().as_("count")) \
    .group_by(User.c.role) \
    .having(func.count() > 5) \
    .aggregate()
```

### Distinct Queries

Currently, `ActiveQuery` does not have a standalone `.distinct()` method. To perform distinct queries, you can use the following alternatives:

*   **Use the `is_distinct` parameter in aggregate functions**:

```python
# Count unique emails
unique_emails = User.query().count(User.c.email, is_distinct=True)

# Calculate sum of unique amounts
unique_total = Order.query().sum_(Order.c.amount, is_distinct=True)

# Calculate average of unique scores
unique_avg = Student.query().avg(Student.c.score, is_distinct=True)
```

### `explain()`

Get query execution plan for performance analysis. **Note: `.explain()` must be used together with `.aggregate()` to retrieve the execution plan.**

```python
# Get query execution plan (requires using aggregate())
plan = User.query().where(User.c.id == 1).explain().aggregate()
print(plan)

# EXPLAIN with options
plan = User.query()\
    .where(User.c.status == 'active')\
    .explain(analyze=True, format='TEXT')\
    .aggregate()
```

### Window Functions

The `select` method supports Window Functions.

```python
from rhosocial.activerecord.backend.expression import rank, WindowSpecification, OrderByClause

# Rank posts by views within each category
# Create window specification
window_spec = WindowSpecification(
    Post.backend().dialect,
    partition_by=[Post.c.category_id],
    order_by=OrderByClause(Post.backend().dialect, [(Post.c.views, "DESC")])
)

# Create window function call and attach the window specification
rank_col = rank(Post.backend().dialect).over(window_spec).as_('rank')

results = Post.query().select(Post.c.title, rank_col).aggregate()
```

* **Notes**:
* Window functions should be imported from `rhosocial.activerecord.backend.expression`, not from the old `window` submodule.
* Functions like `rank`, `row_number`, `dense_rank`, etc. return typed value expressions wrapping a `FunctionCall`.
* Window specifications are created using the `WindowSpecification` class, requiring `dialect`, `partition_by`, and `order_by` parameters.
* To attach the window specification, use `.over(window_spec)`. Assigning `rank_col.window_spec = window_spec` directly is a silent no-op: the typed wrapper swallows the write while rendering reads the call it holds.

## JoinQueryMixin (Join Query)

Provides multi-table join capabilities.

*   `join(target, on=None, alias=None)`: Inner join (INNER JOIN).
*   `left_join(target, on=None, alias=None)`: Left outer join (LEFT JOIN).
*   `right_join(target, on=None, alias=None)`: Right outer join (RIGHT JOIN).
*   `full_join(target, on=None, alias=None)`: Full outer join (FULL JOIN).
*   `cross_join(target, alias=None)`: Cross join (CROSS JOIN).

*   **Usage Examples**:

```python
# Inner Join: Find users who have published posts
User.query().join(Post, on=(User.c.id == Post.c.user_id))

# Left Join: Find all users and their posts (if any)
User.query().left_join(Post, on=(User.c.id == Post.c.user_id))

# Aliased Join (Self Join)
# Find employees and their managers
Manager = User.c.with_table_alias("manager")
User.query().join(User, on=(User.c.manager_id == Manager.id), alias="manager")
```

*   **Notes**:
    *   When referencing columns in join queries, it is recommended to explicitly specify the table name (e.g., `User.c.id`) to avoid ambiguity.
    *   When using aliases, ensure `on` conditions reference columns from the aliased object.

## AggregateQueryMixin (Aggregation)

Provides data statistics and aggregation capabilities.

### Simple Aggregation
Returns scalar values directly.

* `count(column=None)`: Count rows.
* `sum_(column)`: Calculate sum (note the underscore to avoid conflict with Python's built-in `sum`).
* `avg(column)`: Calculate average.
* `min(column)`: Find minimum value.
* `max(column)`: Find maximum value.

### Complex Aggregation
* `aggregate()`: Execute complex aggregation queries, returning a list of dictionaries. **Note: `aggregate()` method does not accept any parameters**.

* **Usage Examples**:

```python
from rhosocial.activerecord.backend.expression import sum_, avg

# Simple stats
total_users = User.query().count()
max_age = User.query().max_(User.c.age)

# Complex aggregation: Calculate total score and average score simultaneously
# Correct usage: Use select() to choose aggregation expressions, then call aggregate()
stats = User.query() \
    .select(
        sum_(User.c.score).as_("total_score"),
        avg(User.c.score).as_("avg_score")
    ) \
    .aggregate()
# Returns: [{'total_score': 1000, 'avg_score': 85.5}]

# Wrong usage (not supported):
# stats = User.query().aggregate(total_score=sum_(...), avg_score=avg(...))  # ❌ aggregate() accepts no parameters
```

* **Notes**:
* The `aggregate()` method does not accept `**kwargs` parameters. To specify multiple aggregation expressions, use the `.select()` method to select aggregation expressions, then call `.aggregate()`.
* The return value is a list of dictionaries, even for single-row results.

## RangeQueryMixin (Range & Convenience Filtering)

Provides common convenience filtering methods, which are internally converted to `where` conditions.

* `in_list(column, values)`: `IN` query.
* `not_in(column, values)`: `NOT IN` query.
* `between(column, start, end)`: `BETWEEN` query.
* `not_between(column, start, end)`: `NOT BETWEEN` query.
* `like(column, pattern)` / `not_like(...)`: Case-sensitive pattern matching.
* `ilike(column, pattern)` / `not_ilike(...)`: Case-insensitive pattern matching.
* `is_null(column)` / `is_not_null(column)`: NULL check.

* **Usage Examples**:

```python
# ID in list
User.query().in_list(User.c.id, [1, 2, 3])

# Name starts with "A"
User.query().like(User.c.name, "A%")

# Age between 20 and 30
User.query().between(User.c.age, 20, 30)

# Check if field is NULL
User.query().is_null(User.c.deleted_at)      # WHERE deleted_at IS NULL
User.query().is_not_null(User.c.email)       # WHERE email IS NOT NULL
```

* **Notes**:
* `like` and `ilike` require manually including wildcards `%` or `_` in the pattern.
* `in_list` with an empty list may generate a `FALSE` condition (depending on dialect).

### Correct Way to Compare with NULL Values

When checking if a field is NULL in SQL, you **must use `IS NULL` or `IS NOT NULL`**, not the `=` or `!=` operators. In Python, use the following approaches:

```python
# ✅ Correct: Use is_null() / is_not_null() methods
User.query().is_null(User.c.deleted_at)
User.query().is_not_null(User.c.email)

# ✅ Correct: Use is_() / is_not() methods (equivalent to above)
User.query().where(User.c.deleted_at.is_(None))
User.query().where(User.c.email.is_not(None))

# ❌ Wrong: Cannot use == None or != None
# User.query().where(User.c.deleted_at == None)  # This violates Python's PEP 8 style guide
# User.query().where(User.c.email != None)       # Similarly not recommended

# ❌ Wrong: Cannot use is None or is not None
# User.query().where(User.c.deleted_at is None)  # 'is' operator cannot be overloaded, this compares object identity
# User.query().where(User.c.email is not None)   # Similarly ineffective
```

**Explanation**:
1. `== None` and `!= None` violate Python's PEP 8 style guide, which recommends using `is None` or `is not None` to compare with `None`.
2. The `is` and `is not` operators cannot be overloaded in Python, so they cannot be used to build SQL expressions. They only compare Python object identity.
3. The `is_()` and `is_not()` methods are provided by the ORM framework specifically for generating `IS NULL` and `IS NOT NULL` SQL clauses.

## RelationalQueryMixin (Eager Loading)

Provides relationship eager loading capabilities to solve the N+1 query problem.
For detailed explanation of caching mechanism and N+1 problem, please refer to [Caching Mechanism](../performance/caching.md).

*   `with_(*relations)`: Eager load relationships.

The `with_()` method supports three main usages:

### 1. Simple Eager Loading

Use relation name strings to load direct relationships.

```python
# Eager load user's posts
users = User.query().with_("posts").all()

# Load multiple relations simultaneously
users = User.query().with_("posts", "profile").all()
```

### 2. Nested Eager Loading

Use dot-separated (`.`) path strings to load deep relationships. When using path syntax, each level of relationship is automatically loaded.

```python
# Load user's posts, and comments for each post
users = User.query().with_("posts.comments").all()

# Load deeper levels: User's posts -> Comments -> Author
users = User.query().with_("posts.comments.author").all()
```

**Equivalent Syntax**: Path syntax expands to a complete path list for each level. The framework automatically loads in the correct order.

```python
# Path syntax
users = User.query().with_("posts.comments").all()

# Equivalent syntax: Each level must be listed (in loading order)
users = User.query().with_("posts", "posts.comments").all()
# Framework loads in order: first posts, then posts.comments
```

**Loading Multiple Independent Paths**: You can load multiple unrelated nested paths simultaneously. The framework will automatically sort and batch load them. Duplicate relations need not be listed multiple times; the framework automatically deduplicates.

```python
# Load user's posts and profile simultaneously
users = User.query().with_("posts", "profile").all()

# Load two independent nested paths simultaneously
# posts.comments and posts.tags are two independent nested chains
users = User.query().with_("posts.comments", "posts.tags").all()

# Equivalent syntax (each level must be listed, framework auto-deduplicates)
users = User.query().with_("posts", "posts.comments", "posts.tags").all()
# Note: posts only needs to be listed once; framework applies it to all dependent paths
```

### 3. Eager Loading with Modifiers

Use a tuple `(relation_name, modifier_func)` to customize the related query (e.g., filtering, sorting).

*   `modifier_func` is a function that receives the **raw query object**, with parameter type `ActiveQuery` (or `AsyncActiveQuery` for async version).
*   Users only need to **attach specific conditions** to this query object, **without calling terminal methods** (like `.all()`, `.one()`, etc.).
*   The function must return an `ActiveQuery` or `AsyncActiveQuery` instance.
*   **Note**: Do not duplicate the same relation; the later one will override the earlier one, causing the first to become ineffective.

```python
# Eager load user's posts, but only load those with status 'published'
# lambda parameter q is an ActiveQuery instance, just attach .where() condition
users = User.query().with_(
    ("posts", lambda q: q.where(Post.c.status == 'published'))
).all()

# Eager load comments for posts, ordered by creation time descending
# Just attach .order_by() condition, return the modified query object
posts = Post.query().with_(
    ("comments", lambda q: q.order_by((Comment.c.created_at, "DESC")))
).all()

# Mixed usage: Nested loading + Modifiers
users = User.query().with_(
    "posts",
    ("posts.comments", lambda q: q.where(Comment.c.is_deleted == False))
).all()

# Wrong example: Same relation appears twice, the second overrides the first
# posts is defined twice, the second will override the first, invalidating the first condition
users = User.query().with_(
    ("posts", lambda q: q.where(Post.c.status == 'published')),
    ("posts", lambda q: q.order_by(Post.c.created_at))  # This overrides the above condition
).all()
```

*   **Notes**:
    *   Relation names must match `HasOne`, `HasMany`, `BelongsTo` field names defined in the model.
    *   The modifier function must return the query object.

### 4. Advanced: Parameter Expansion and Precedence Rules

The `with_()` method has specific rules for handling multiple parameters with modifiers. Understanding these rules helps avoid common pitfalls.

#### Parameter Expansion Rule

Each parameter is expanded to its full path chain. The query modifier only applies to the **target relation** (the last one in the path), not to intermediate relations:

```python
# Parameter 'posts.comments' expands to:
# - 'posts' -> None (intermediate, no modifier)
# - 'posts.comments' -> modifier1 (target, has modifier)

User.query().with_(
    ('posts.comments', lambda q: q.where(Comment.c.is_deleted == False))
)
# Result: posts has no modifier, posts.comments has the modifier
```

#### Later Parameters Take Precedence

When later parameters overwrite earlier ones, the newer parameter always wins. This follows Yii2 behavior:

```python
# When later parameters overwrite earlier ones:
('posts.comments', m1) + ('posts.comments.user', m2) results in:
- 'posts' -> None (from 2nd, overwrites!)
- 'posts.comments' -> m2 (from 2nd, overwrites m1!)
- 'posts.comments.user' -> m2
```

**Therefore, if you don't want a modifier to be overwritten, place it later in the parameter list:**

```python
# Correct order: m1 will be used
User.query().with_(
    ('posts.comments.user', m2),  # Later - applied first
    ('posts.comments', m1),        # Earlier - applied second (wins)
)

# Wrong order: m2 will overwrite m1
User.query().with_(
    ('posts.comments', m1),        # Earlier - will be overwritten
    ('posts.comments.user', m2),  # Later - wins
)
```

#### Named Functions vs Lambdas

For complex modifiers, prefer using **named functions** instead of lambdas. Named functions provide better debuggability:

```python
# Recommended: named function (shown with full name in warnings)
def filter_published(q):
    return q.where(Post.c.status == 'published')

User.query().with_(('posts', filter_published))

# Avoid for complex cases: lambda (shown as <lambda> in warnings)
User.query().with_(('posts', lambda q: q.where(...)))
```

When a modifier is overwritten, the system logs a warning showing the function names. Named functions will display their fully qualified name (e.g., `module.filter_published`), while lambdas only show `<lambda>`, making debugging harder.

#### Validation and Error Handling

The `with_()` method performs full validation of relation paths:

- **Invalid Relation Path**: Raises `InvalidRelationPathError` for empty strings, leading/trailing dots, or consecutive dots
- **Relation Not Found**: Raises `RelationNotFoundError` if any relation in the path doesn't exist on its respective model

```python
# These will raise errors:
User.query().with_('')  # InvalidRelationPathError: Relation path cannot be empty
User.query().with_('.posts')  # InvalidRelationPathError: cannot start with dot
User.query().with_('invalid_relation')  # RelationNotFoundError
```

## Set Operation Initiation

`ActiveQuery` instances can serve as the left operand for set operations, performing set operations with another `ActiveQuery`, `CTEQuery`, or `SetOperationQuery` instance. In addition to method calls, it also supports using Python operator overloading to initiate set operations.

*   `union(other)` or `+`: Initiate a UNION operation.
*   `intersect(other)` or `&`: Initiate an INTERSECT operation.
*   `except_(other)` or `-`: Initiate an EXCEPT operation.

The returned object is a `SetOperationQuery` instance, which can be further chained (e.g., `order_by`, `limit`, etc.) or executed (`to_sql`).

**Notes**:
*   **No one/all methods**: `SetOperationQuery` does not have `.one()` and `.all()` methods; these are exclusive to `ActiveQuery` / `AsyncActiveQuery`.
*   **Sync-Async Parity**: Set operations follow sync-async parity principles, **cannot be mixed**. Sync `ActiveQuery` can only perform set operations with sync queries, and vice versa for async.

*   **Usage Examples**:

```python
q1 = User.query().where(User.c.age > 20)
q2 = User.query().where(User.c.age < 30)

# Using method calls
union_q = q1.union(q2)

# Using operator overloading
intersect_q = q1 & q2  # INTERSECT
except_q = q1 - q2     # EXCEPT
union_q_op = q1 + q2   # UNION

# Inspect SQL
sql, params = intersect_q.to_sql()
print(sql)
# SELECT * FROM users WHERE age > ? INTERSECT SELECT * FROM users WHERE age < ?

# SetOperationQuery has no .one() or .all() methods, only .to_sql() to inspect SQL
# To get results, need to convert to list or other methods
```

## Predefined Query Scopes

To improve code reusability and readability, it is recommended to define class methods in the Model class to encapsulate common query conditions. This is similar to the Scope concept in other frameworks.

Since `Model.query()` returns a new query object, you can chain methods on top of it and return the configured query object.

### Example

Suppose we have a blog system with `Post` and `Comment` models. We often want to query "published posts with the most comments".

```python
class Post(Model):
    # ... field definitions ...

    @classmethod
    def query_published(cls):
        """Predefined query: Only published posts"""
        return cls.query().where(cls.c.status == "published")

    @classmethod
    def query_with_most_comments(cls):
        """Predefined query: Ordered by comment count descending"""
        # Assuming Comment table has post_id field
        return cls.query_published() \
            .select(cls.c.title, func.count(Comment.c.id).as_("comment_count")) \
            .left_join(Comment, on=(cls.c.id == Comment.c.post_id)) \
            .group_by(cls.c.id) \
            .order_by(("comment_count", "DESC"))

# Usage
# Get top 5 published posts with most comments
top_posts = Post.query_with_most_comments().limit(5).all()
```

Benefits of this pattern:
1.  **Encapsulation**: The caller doesn't need to know the underlying Join and Where conditions.
2.  **Chainability**: Returns an `ActiveQuery` object, so you can continue to call `limit()`, `offset()`, `all()`, etc.
3.  **Reusability**: `query_with_most_comments` reuses `query_published` internally.

## Sync-Async Parity in Query Operations

The **Sync-Async Parity** principle ensures that `ActiveQuery` and `AsyncActiveQuery` provide equivalent functionality with consistent APIs. The same query building methods are available in both implementations:

```python
# Synchronous query
users_sync = User.query().where(User.c.active == True).all()

# Asynchronous query - same API, just with await
async def get_users_async():
    users_async = await AsyncUser.query().where(AsyncUser.c.active == True).all()
    return users_async
```

## Execution Methods

These methods trigger database queries and return results.

*   `all() -> List[Model]`: Return a list of all matching model instances.
*   `one() -> Optional[Model]`: Return the first matching record, or None if none found.
*   `exists() -> bool`: Check if matching records exist.
    *   Provided by `AggregateQueryMixin`.
*   `aggregate() -> List[Dict]`: Return a list of raw dictionaries (not mapped to model instances), commonly used for statistical analysis.
    *   Difference from `.all()` / `.one()`: Returns dictionaries instead of model instances, suitable for data statistics without model encapsulation.
    *   **Works with `.explain()`**: To get query execution plans, use `.explain().aggregate()`.
*   `to_sql() -> Tuple[str, List[Any]]`: Return the generated SQL statement and parameters (does not execute query).

*   **Debugging Tips**:
    *   Call `to_sql()` before `all()` or `one()` to inspect the generated SQL, which is very helpful for troubleshooting.

```python
sql, params = User.query().where(User.c.id == 1).to_sql()
print(sql, params)
# SELECT * FROM users WHERE id = ? [1]
```

## Query Lifecycle and Execution Flow

To better understand how `ActiveQuery` works, the following diagrams illustrate the execution lifecycles of the `all()`, `one()`, and `aggregate()` methods.

The **Sync-Async Parity** ensures that both synchronous and asynchronous implementations follow the same architectural patterns and provide equivalent functionality, with the only difference being the use of `await` for asynchronous operations.

**Important Note**: `ActiveQuery` itself is not responsible for concatenating SQL strings. It simply calls the underlying **Expression System** to construct queries. All SQL generation work is delegated to the expression system, ensuring SQL safety and compatibility with different database dialects.

### 1. Lifecycle of `all()` and `one()`

These methods are primarily used to retrieve model instances. The process includes expression construction, SQL generation, database execution, data mapping, and model instantiation.

```mermaid
sequenceDiagram
    participant User
    participant Query as ActiveQuery
    participant Expr as Expression System
    participant Model as ActiveRecord Model
    participant Backend as Database Backend

    User->>Query: Call all() / one()
    
    rect rgb(240, 248, 255)
        Note over Query, Expr: 1. SQL Generation (Delegated to Expression System)
        Query->>Expr: Construct QueryStatement
        Note right of Query: Assemble Select, From, Where...<br/>(one() uses temporary Limit=1)
        Expr->>Expr: to_sql()
        Expr-->>Query: Return (sql, params)
    end

    rect rgb(255, 250, 240)
        Note over Query: 2. Preparation
        Query->>Model: get_column_adapters()
        Model-->>Query: Return column adapters
    end

    rect rgb(240, 255, 240)
        Note over Query: 3. Database Interaction
        alt all()
            Query->>Backend: fetch_all(sql, params)
        else one()
            Query->>Backend: fetch_one(sql, params)
        end
        Backend-->>Query: Return Raw Rows
    end

    rect rgb(255, 240, 245)
        Note over Query: 4. Result Processing (ORM)
        loop For each row
            Query->>Model: _map_columns_to_fields()
            Note right of Query: Map DB columns to fields
            Query->>Model: create_from_database()
            Note right of Query: Instantiate Model
        end
    end

    rect rgb(230, 230, 250)
        Note over Query: 5. Eager Loading
        opt with() configured
            Query->>Query: _load_relations()
            Note right of Query: Batch load related data<br/>and populate model instances
        end
    end

    Query-->>User: Return List[Model] or single Model
```

### 2. Lifecycle of `aggregate()`

The `aggregate()` method returns raw dictionary data, typically used for statistical analysis or scenarios where model instantiation is not required. It also relies on the expression system for SQL generation.

```mermaid
sequenceDiagram
    participant User
    participant Query as ActiveQuery
    participant Expr as Expression System
    participant Backend as Database Backend

    User->>Query: Call aggregate()

    alt explain() enabled
        Note over Query, Expr: EXPLAIN Mode
        Query->>Expr: Construct ExplainStatement
        Expr->>Expr: to_sql()
        Expr-->>Query: Return (sql, params)
        Query->>Backend: fetch_all(sql, params)
        Backend-->>Query: Return execution plan
        Query-->>User: Return Plan Data
    else Standard Mode
        Note over Query, Expr: Standard Aggregation
        Query->>Expr: Construct QueryStatement
        Expr->>Expr: to_sql()
        Expr-->>Query: Return (sql, params)
        Query->>Backend: fetch_all(sql, params)
        Backend-->>Query: Return List[Dict]
        Query-->>User: Return List[Dict]
    end
```


The **Sync-Async Parity** ensures that both synchronous and asynchronous implementations follow the same architectural patterns and provide equivalent functionality, with the only difference being the use of `await` for asynchronous operations.

