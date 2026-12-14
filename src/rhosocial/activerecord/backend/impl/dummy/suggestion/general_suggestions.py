# src/rhosocial/activerecord/backend/impl/dummy/suggestion/general_suggestions.py
"""Dummy dialect's non-type production suggestions."""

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

class DummyCreateTableLayoutSuggestionMixin:
    def suggest_create_table_layout(
        self, request: CreateTableLayoutRequest = _DEFAULT_CREATE_TABLE_LAYOUT_REQUEST
    ) -> CreateTableLayoutSuggestion:
        # Assembled from the capability probes, so the answer cannot drift
        # from what the dialect actually renders.
        inline_index = self.supports_inline_index()
        inline_comment = self.supports_table_comment()
        single = inline_index and inline_comment
        honoured = []
        reasons = {}
        if not request.has_indexes or inline_index:
            honoured.append(CreateTableLayoutProperty.INLINE_INDEX.value)
        else:
            reasons[CreateTableLayoutProperty.INLINE_INDEX.value] = (
                "the dummy dialect cannot inline indexes"
            )
        if not request.has_comments or inline_comment:
            honoured.append(CreateTableLayoutProperty.INLINE_COMMENT.value)
        else:
            reasons[CreateTableLayoutProperty.INLINE_COMMENT.value] = (
                "the dummy dialect cannot inline comments"
            )
        return CreateTableLayoutSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=(
                CreateTableLayoutStrategy.SINGLE
                if single
                else CreateTableLayoutStrategy.SPLIT
            ),
            inline_index=inline_index,
            inline_comment=inline_comment,
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                honoured,
                reasons,
            ),
        )
