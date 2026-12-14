# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/partition_scheme_change_suggestion.py
"""SQLite's partition scheme-change suggestion.

SQLite has no table partitioning, so a change between two partition
declarations has no DDL statement to suggest. The answer is an explicit
refusal with alternatives, not a missing protocol: a consumer can report it as
unavailable instead of falling back to a structural skip.
"""

from rhosocial.activerecord.backend.suggestion.definitions.change_plan import (
    ChangePointFallback,
    PartitionSchemeChangeRequest,
    PartitionSchemeChangeSuggestion,
    change_point_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST = PartitionSchemeChangeRequest()

class SQLitePartitionSchemeChangeSuggestionMixin:
    """Answer SQLite's lack of partition DDL explicitly."""

    def suggest_partition_scheme_change(
        self, request: PartitionSchemeChangeRequest = _DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST
    ) -> PartitionSchemeChangeSuggestion:
        """Refuse with the rebuild/migration alternatives SQLite really has."""
        return PartitionSchemeChangeSuggestion(
            SuggestionAnswerStatus.REFUSED,
            SuggestionValueState.ABSENT,
            alternatives=(
                ChangePointFallback.REBUILD,
                ChangePointFallback.MIGRATION,
            ),
            reason=(
                "SQLite has no ALTER TABLE partition DDL; rebuild the table or "
                "migrate the data outside this statement"
            ),
            property_reports=change_point_reports(request.requested),
        )


__all__ = ["SQLitePartitionSchemeChangeSuggestionMixin"]
