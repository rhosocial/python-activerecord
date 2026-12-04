# src/rhosocial/activerecord/backend/suggestion/protocols/partition_build_suggestion.py
"""PartitionBuildSuggestionSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.suggestion.protocols`.

This is a **backend suggestion** capability: the dialect answers how to
declare a partitioned table at CREATE TABLE time (inline clause, separate
CREATE TABLE statement, or function+scheme chain). It answers only the
"how" question; the caller owns the plan/design.
Minimal protocol (one ``suggest_*`` method, no ``supports``/``format``), immutable
tri-state suggestion value, no core mixin default -- per the backend-suggestion spec.
"""

from typing import Protocol, runtime_checkable, TYPE_CHECKING
from ..definitions import PartitionRequest, PartitionBuildSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.suggestion import PartitionBuildSuggestion


@runtime_checkable
class PartitionBuildSuggestionSupport(Protocol):
    """A dialect's suggested DDL action chain to declare a partitioned table at CREATE TABLE time."""

    def suggest_partition_build(self, request: PartitionRequest) -> "PartitionBuildSuggestion":
        """Suggest how to declare a partitioned table at CREATE TABLE time for the request's strategy.

        ``request`` carries the strategy and every plan field the verb may read.
        The returned ``operations`` is an ordered expression chain (apply),
        ``False`` (this backend has no such mechanism), or ``None`` (no action).
        """
        ...  # pragma: no cover
