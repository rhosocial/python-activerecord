# src/rhosocial/activerecord/backend/suggestion/protocols/partition_scheme_change_suggestion.py
"""PartitionSchemeChangeSuggestionSupport protocol.

Backend suggestion capability: the dialect answers how to move a table from
one partitioning scheme to another. This is the migration-time counterpart of
``PartitionMaintenanceSuggestionSupport``: the latter answers a caller-supplied
maintenance operation, while this one is driven by the old/new declarations in
the request.
"""

from typing import Protocol, runtime_checkable

from ..definitions.change_plan import (
    PartitionSchemeChangeRequest,
    PartitionSchemeChangeSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST = PartitionSchemeChangeRequest()

@runtime_checkable
class PartitionSchemeChangeSuggestionSupport(Protocol):
    """Answers how to convert a table from one partitioning scheme to another."""

    def suggest_partition_scheme_change(
        self, request: PartitionSchemeChangeRequest = _DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST
    ) -> PartitionSchemeChangeSuggestion:
        """Answer with an ordered expression chain, or a refusal with alternatives."""
        ...  # pragma: no cover
