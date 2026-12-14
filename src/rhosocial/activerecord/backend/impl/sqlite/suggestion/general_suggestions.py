# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/general_suggestions.py
"""SQLite's non-type production suggestions."""

from rhosocial.activerecord.backend.suggestion.definitions.create_table_layout import (
    CreateTableLayoutProperty,
    CreateTableLayoutRequest,
    CreateTableLayoutStrategy,
    CreateTableLayoutSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_CREATE_TABLE_LAYOUT_REQUEST = CreateTableLayoutRequest()

class SQLiteCreateTableLayoutSuggestionMixin:
    def suggest_create_table_layout(
        self, request: CreateTableLayoutRequest = _DEFAULT_CREATE_TABLE_LAYOUT_REQUEST
    ) -> CreateTableLayoutSuggestion:
        # SQLite renders neither inline indexes nor inline comments in CREATE TABLE.
        return CreateTableLayoutSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=CreateTableLayoutStrategy.SPLIT,
            inline_index=False,
            inline_comment=False,
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [],
                {
                    CreateTableLayoutProperty.INLINE_INDEX.value: (
                        "SQLite cannot inline indexes into CREATE TABLE"
                    ),
                    CreateTableLayoutProperty.INLINE_COMMENT.value: (
                        "SQLite cannot inline comments into CREATE TABLE"
                    ),
                },
            ),
        )
