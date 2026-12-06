# src/rhosocial/activerecord/backend/suggestion/protocols/partition_maintenance_suggestion.py
"""PartitionMaintenanceSuggestionSupport protocol.

One decision point, one protocol, one method. The maintenance intent is a
request field (:class:`PartitionOperation`), not a separate protocol: every
operation shares the same request and answer shape.

This is a **backend suggestion** capability: the dialect answers how to carry
out the requested partition maintenance operation (a native statement, an
ordered multi-step chain, or a refusal that names an alternative). It answers
only the "how" question; the caller owns the plan/design and the authorization.
Minimal protocol (one ``suggest_*`` method, no ``supports``/``format``),
immutable value, no core mixin default -- per the backend-suggestion spec.
"""

from typing import Protocol, runtime_checkable, TYPE_CHECKING

from ..definitions import PartitionMaintenanceSuggestion, PartitionRequest

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.suggestion import PartitionMaintenanceSuggestion


@runtime_checkable
class PartitionMaintenanceSuggestionSupport(Protocol):
    """A dialect's suggested action chain for one partition-maintenance operation."""

    def suggest_partition_maintenance(
        self, request: PartitionRequest
    ) -> "PartitionMaintenanceSuggestion":
        """Suggest how to carry out ``request.operation`` for the given request.

        ``request`` carries the operation, the strategy and every plan field the
        operation may read. The returned value is ``valued`` (an ordered
        expression chain), ``absorbed`` (the engine does the work; nothing may be
        appended), or ``absent`` (no action, or a refusal that names at least one
        :class:`PartitionFallback` alternative and explains itself).
        """
        ...  # pragma: no cover
