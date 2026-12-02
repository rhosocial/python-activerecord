# Relation Cache Backends

Relation caching goes through a pluggable `CacheBackend` protocol, so the storage behind
it can be swapped.

## The cache backend protocol

Every backend implements `CacheBackend[T]`:

```python
from typing import Protocol, Optional, TypeVar, Generic

class CacheBackend(Protocol[T]):
    def get(self, key: str) -> Optional[CacheResult[T]]: ...
    def set(self, key: str, value: T, ttl: Optional[int] = None) -> None: ...
    def delete(self, key: str) -> None: ...
```

## Built-in backends

### InMemoryCache (default)

The in-memory backend is the default. It stores entries on the model instance, in the
`_relation_cache_{name}` attribute.

```python
from rhosocial.activerecord.relation.cache_backends.in_memory import InMemoryCache

# create an in-memory cache (usually unnecessary: the default instance is used)
cache = InMemoryCache()
```

### RedisCache (distributed)

The Redis backend shares a cache across processes and instances.

```python
from rhosocial.activerecord.relation.cache_backends.redis import RedisCache
import redis.asyncio as aioredis

# configure Redis
redis_client = aioredis.from_url("redis://localhost:6379/0")

# create the Redis backend
cache = RedisCache(
    client=redis_client,
    ttl=600,           # entry lifetime in seconds
    prefix="myapp:"    # key prefix
)
```

## Cache serialization

`CacheSerializer` supports three formats:

| Format | Class | Notes |
|--------|-------|-------|
| JSON | `JsonSerializer` | Portable and readable; suits simple data |
| MessagePack | `MsgPackSerializer` | Compact binary, a balanced choice |
| Pickle | `PickleSerializer` | Native to Python; handles complex objects |

```python
from rhosocial.activerecord.relation.cache_backends._protocol import CacheSerializer

class CustomSerializer(CacheSerializer):
    def serialize(self, value) -> bytes: ...
    def deserialize(self, data: bytes): ...
```

## CacheResult metadata

Every cache lookup returns a result carrying metadata:

```python
from rhosocial.activerecord.relation.cache_backends._protocol import CacheResult

result = cache.get("my_key")
if result:
    print(f"Origin: {result.origin}")   # "cache" or "database"
    print(f"Age: {result.age}s")        # seconds already cached
    print(f"TTL left: {result.ttl}s")   # remaining lifetime
```

## Custom backends

Implement the `CacheBackend` protocol:

```python
from typing import Optional
from rhosocial.activerecord.relation.cache_backends._protocol import CacheBackend, CacheResult

class MyBackend(CacheBackend[dict]):
    def get(self, key: str) -> Optional[CacheResult[dict]]:
        # read from your own storage
        ...

    def set(self, key: str, value: dict, ttl: Optional[int] = None) -> None:
        # write to your own storage
        ...

    def delete(self, key: str) -> None:
        # remove from your own storage
        ...
```
