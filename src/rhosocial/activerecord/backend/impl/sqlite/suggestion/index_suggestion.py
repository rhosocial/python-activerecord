# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/index_suggestion.py
"""SQLite's index suggestions: B-tree is the only access method."""

from rhosocial.activerecord.backend.suggestion.definitions.index_type import (
    IndexTypeRequest,
    IndexTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

#: SQLite's only index access method.
SQLITE_INDEX_TYPES = ("BTREE",)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_INDEX_TYPE_REQUEST = IndexTypeRequest()

class SQLiteIndexSuggestionMixin:
    def suggest_index_types(
        self, request: IndexTypeRequest = _DEFAULT_INDEX_TYPE_REQUEST
    ) -> IndexTypeSuggestion:
        types = SQLITE_INDEX_TYPES
        reports = suggestion_property_reports(
            [property_.value for property_ in request.requested],
            ["types", "using_clause"],
        )
        if request.preferred is None:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.ABSENT,
                types,
                property_reports=reports,
            )
        preferred = request.preferred.upper()
        if preferred in types:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.VALUED,
                types,
                type=preferred,
                property_reports=reports,
            )
        if request.strict:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                types,
                alternatives=types,
                reason=f"SQLite has no {preferred} index type",
                property_reports=suggestion_property_reports(
                    [property_.value for property_ in request.requested],
                    [],
                    {
                        "types": f"SQLite has no {preferred} index type",
                        "using_clause": "no USING clause can be formatted without a type",
                    },
                ),
            )
        return IndexTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            types,
            reason=f"{preferred} is unavailable; the dialect keeps its default",
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [],
                {
                    "types": f"SQLite has no {preferred} index type",
                    "using_clause": "no USING clause is formatted for the default",
                },
            ),
        )
