# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/batch_limits_suggestion.py
"""SQLite's static batch dimensions.

SQLite caps the number of bound variables in one statement. The default was
999 through 3.31 and 32766 from 3.32 (``SQLITE_MAX_VARIABLE_NUMBER``); it is a
compile-time setting, so the version threshold is the only static fact
available. A ``SELECT`` result-width limit is unrelated to this.

The formatted length is ``SQLITE_MAX_LENGTH``'s documented default of one
billion characters -- a compile-time ceiling like the variable one, so equally
static. It bounds a literal IN list, which binds no parameter and therefore
answers to neither of the count dimensions; measured locally on 3.50.4, a
literal list of 60000 formats and runs while the 32767th *bound* variable is
already refused.
"""

from rhosocial.activerecord.backend.suggestion.definitions.batch_limits import (
    BatchLimitStrategy,
    BatchLimitsRequest,
    BatchLimitsSuggestion,
    BatchOperationKind,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

#: ``SQLITE_MAX_LENGTH``'s documented default, in characters.
SQLITE_MAX_SQL_LENGTH = 1_000_000_000



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_BATCH_LIMITS_REQUEST = BatchLimitsRequest()

class SQLiteBatchLimitsSuggestionMixin:
    """Answer the variable budget one SQLite statement has."""

    def suggest_batch_limits(
        self, request: BatchLimitsRequest = _DEFAULT_BATCH_LIMITS_REQUEST
    ) -> BatchLimitsSuggestion:
        limit = 32766 if self.version_at_least((3, 32, 0)) else 999
        honoured = ["max_parameters", "max_sql_length", "rows_per_statement"]
        reasons = {
            "max_rows": "SQLite has no static row-count limit",
            "default_rows": "SQLite suggests no default batch size",
        }
        reports = suggestion_property_reports(
            [property_.value for property_ in request.requested],
            honoured,
            reasons,
        )
        capacity = (
            limit // request.parameters_per_row
            if request.parameters_per_row > 0
            else None
        )
        if (
            capacity is not None
            and request.row_count is not None
            and request.row_count > capacity
        ):
            alternatives = [BatchLimitStrategy.SMALLER_BATCH]
            if request.operation in (
                BatchOperationKind.SELECT_IN,
                BatchOperationKind.DELETE,
            ):
                alternatives.append(BatchLimitStrategy.LITERAL_IN_LIST)
            return BatchLimitsSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=tuple(alternatives),
                reason=(
                    f"{request.row_count} rows x {request.parameters_per_row} "
                    f"parameters exceeds SQLite's {limit}-variable budget"
                ),
                property_reports=reports,
            )
        rows_per_statement = capacity
        if request.row_count is not None:
            rows_per_statement = (
                request.row_count
                if capacity is None
                else min(capacity, request.row_count)
            )
        return BatchLimitsSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            max_parameters=limit,
            max_sql_length=SQLITE_MAX_SQL_LENGTH,
            rows_per_statement=rows_per_statement,
            property_reports=reports,
        )


__all__ = ["SQLiteBatchLimitsSuggestionMixin", "SQLITE_MAX_SQL_LENGTH"]
