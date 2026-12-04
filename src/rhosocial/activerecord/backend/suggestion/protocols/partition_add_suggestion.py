# src/rhosocial/activerecord/backend/suggestion/protocols/partition_add_suggestion.py
"""PartitionAddSuggestionSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.suggestion.protocols`.

This is a **backend suggestion** capability: the dialect answers how to
add/attach a new partition (ADD PARTITION / CREATE TABLE PARTITION OF /
SPLIT RANGE / auto-on-first-row). It answers only the "how" question; the
caller owns the plan/design.
Minimal protocol (one ``suggest_*`` method, no ``supports``/``format``), immutable
tri-state suggestion value, no core mixin default -- per the backend-suggestion spec.
"""

from typing import Protocol, runtime_checkable, TYPE_CHECKING
from ..definitions import PartitionRequest, PartitionAddSuggestion

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.suggestion import PartitionAddSuggestion


@runtime_checkable
class PartitionAddSuggestionSupport(Protocol):
    """A dialect's suggested DDL action chain to add/attach a new partition to an existing table."""

    def suggest_partition_add(self, request: PartitionRequest) -> "PartitionAddSuggestion":
        """Suggest how to add/attach a new partition to an existing table for the request's strategy.

        ``request`` carries the strategy and every plan field the verb may read.
        The returned ``operations`` is an ordered expression chain (apply),
        ``False`` (this backend has no such mechanism), or ``None`` (no action).
        """
        ...  # pragma: no cover
