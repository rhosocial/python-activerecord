# src/rhosocial/activerecord/backend/impl/sqlite/explain/__init__.py
"""
SQLite EXPLAIN result types.

``analyze_index_usage()`` on both result types returns the shared
:class:`rhosocial.activerecord.backend.explain.IndexUsage` enum member
(``FULL_SCAN``, ``INDEX_WITH_LOOKUP``, ``COVERING_INDEX`` or ``UNKNOWN``);
each member also exposes the ``is_full_scan`` / ``is_index_used`` /
``is_covering_index`` properties that the result classes delegate to.

Quick start::

    from rhosocial.activerecord.backend.impl.sqlite.explain import (
        SQLiteExplainRow,
        SQLiteExplainQueryPlanRow,
        SQLiteExplainResult,
        SQLiteExplainQueryPlanResult,
    )
"""

from .types import (
    SQLiteExplainRow,
    SQLiteExplainQueryPlanRow,
    SQLiteExplainResult,
    SQLiteExplainQueryPlanResult,
)

__all__ = [
    "SQLiteExplainRow",
    "SQLiteExplainQueryPlanRow",
    "SQLiteExplainResult",
    "SQLiteExplainQueryPlanResult",
]
