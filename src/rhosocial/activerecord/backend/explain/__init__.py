# src/rhosocial/activerecord/backend/explain/__init__.py
"""
Backend EXPLAIN support — protocols, mixins, usage vocabulary, and result base class.

Quick start::

    from rhosocial.activerecord.backend.explain import (
        BaseExplainResult,
        ExplainIndexUsage,
        IndexUsage,
        SyncExplainBackendProtocol,
        AsyncExplainBackendProtocol,
        SyncExplainBackendMixin,
        AsyncExplainBackendMixin,
    )
"""

from .types import BaseExplainResult
from .usage import ExplainIndexUsage, IndexUsage
from .protocols import SyncExplainBackendProtocol, AsyncExplainBackendProtocol
from .backend_mixin import (
    _ExplainMixinBase,
    SyncExplainBackendMixin,
    AsyncExplainBackendMixin,
)

__all__ = [
    # Result base class
    "BaseExplainResult",
    # Shared plan-level index-usage vocabulary
    "IndexUsage",
    "ExplainIndexUsage",
    # Protocols (sync / async — strictly separated)
    "SyncExplainBackendProtocol",
    "AsyncExplainBackendProtocol",
    # Mixins (sync / async — strictly separated)
    "_ExplainMixinBase",
    "SyncExplainBackendMixin",
    "AsyncExplainBackendMixin",
]
