# src/rhosocial/activerecord/backend/impl/dummy/suggestion/explain_format_suggestion.py
"""Dummy dialect's EXPLAIN-format suggestion.

The dummy dialect advertises every EXPLAIN format and every EXPLAIN option, so
a preferred format is always honoured and the default answer stays JSON. The
property reports stay honest rather than optimistic: a property is honoured
only when the request carries the facts that make it meaningful.
"""

from ....suggestion import (
    ExplainFormat,
    ExplainFormatRequest,
    ExplainFormatSuggestion,
    ExplainProperty,
    SuggestionAnswerStatus,
    SuggestionValueState,
    suggestion_property_reports,
)
from ....suggestion.protocols import ExplainFormatSuggestionSupport

__all__ = ["DummyExplainFormatSuggestionMixin"]

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_REQUEST = ExplainFormatRequest()


def _honoured_properties(request: ExplainFormatRequest):
    """The requested properties this dialect can honour, and why not the rest."""
    honoured = [ExplainProperty.FORMAT.value]
    reasons = {}
    if request.analyze:
        honoured.append(ExplainProperty.ANALYZE.value)
        honoured.append(ExplainProperty.ACTUAL_PLAN.value)
    else:
        reasons[ExplainProperty.ANALYZE.value] = "the request asks for an estimated plan"
        reasons[ExplainProperty.ACTUAL_PLAN.value] = "the request asks for an estimated plan"
    if any(table.partitioned for table in request.tables):
        honoured.append(ExplainProperty.PARTITION_PRUNING.value)
    else:
        reasons[ExplainProperty.PARTITION_PRUNING.value] = "no partitioned table was supplied"
    return honoured, reasons


class DummyExplainFormatSuggestionMixin(ExplainFormatSuggestionSupport):
    """Answer the shared EXPLAIN-format question with the dummy's full matrix."""

    def suggest_explain_format(
        self, request: ExplainFormatRequest = _DEFAULT_REQUEST
    ) -> ExplainFormatSuggestion:
        chosen = request.preferred if request.preferred is not None else ExplainFormat.JSON
        honoured, reasons = _honoured_properties(request)
        return ExplainFormatSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            format=chosen,
            property_reports=suggestion_property_reports(
                requested=[property_.value for property_ in request.requested],
                honoured=honoured,
                reasons=reasons,
            ),
        )
