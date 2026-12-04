# src/rhosocial/activerecord/backend/suggestion/protocols/partition_drop_suggestion.py
"""PartitionDropSuggestionSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.suggestion.protocols`.

This is a **backend suggestion** capability: the dialect answers how to
drop/detach a partition (DROP PARTITION / DROP TABLE child / MERGE RANGE /
DROP PARTITION ID). It answers only the "how" question; the caller owns the
plan/design.
Minimal protocol (one ``suggest_*`` method, no ``supports``/``format``), immutable
tri-state suggestion value, no core mixin default -- per the backend-suggestion spec.
"""

from typing import Protocol, runtime_checkable, TYPE_CHECKING
from ..definitions import PartitionRequest, PartitionDropSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.suggestion import PartitionDropSuggestion


@runtime_checkable
class PartitionDropSuggestionSupport(Protocol):
    """A dialect's suggested DDL action chain to drop/detach a partition from a table."""

    def suggest_partition_drop(self, request: PartitionRequest) -> "PartitionDropSuggestion":
        """Suggest how to drop/detach a partition from a table for the request's strategy.

        ``request`` carries the strategy and every plan field the verb may read.
        The returned ``operations`` is an ordered expression chain (apply),
        ``False`` (this backend has no such mechanism), or ``None`` (no action).
        """
        ...  # pragma: no cover
