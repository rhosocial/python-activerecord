# src/rhosocial/activerecord/backend/explain/usage.py
"""Shared EXPLAIN index-usage vocabulary.

Different engines spell index usage differently in their plan output, but the
plan-level verdict is a closed set of four facts about one execution:

* a full scan (no index used);
* an index used with a table lookup;
* a covering index (no table lookup);
* unknown, because the plan did not settle the question.

``IndexUsage`` is a ``str`` Enum so existing consumers that compare against
the historical string literals keep working: ``IndexUsage.COVERING_INDEX ==
"covering_index"`` is true, and ``str(member)`` prints the lowercase word.
"""

from __future__ import annotations

from enum import Enum

from typing_extensions import Protocol, runtime_checkable


class IndexUsage(str, Enum):
    """How an EXPLAIN plan used (or did not use) an index."""

    __str__ = str.__str__

    FULL_SCAN = "full_scan"
    INDEX_WITH_LOOKUP = "index_with_lookup"
    COVERING_INDEX = "covering_index"
    UNKNOWN = "unknown"

    @property
    def is_full_scan(self) -> bool:
        """Whether the plan reports a full table scan with no index."""
        return self is IndexUsage.FULL_SCAN

    @property
    def is_index_used(self) -> bool:
        """Whether the plan reports any index access (covering or lookup)."""
        return self in (IndexUsage.INDEX_WITH_LOOKUP, IndexUsage.COVERING_INDEX)

    @property
    def is_covering_index(self) -> bool:
        """Whether the plan reports a covering index with no table lookup."""
        return self is IndexUsage.COVERING_INDEX


@runtime_checkable
class ExplainIndexUsage(Protocol):
    """Protocol for EXPLAIN results that classify their index usage.

    Implementations return an :class:`IndexUsage` member.  Comparing the
    result to a legacy string literal still works because the enum inherits
    from ``str``.
    """

    def analyze_index_usage(self) -> IndexUsage:
        """Return the plan-level index-usage verdict."""
        ...  # pragma: no cover


__all__ = ["IndexUsage", "ExplainIndexUsage"]
