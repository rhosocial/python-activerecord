# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/batch_limits_suggestion.py
"""SQLite's static batch dimensions.

SQLite caps the number of bound variables in one statement. The default was
999 through 3.31 and 32766 from 3.32 (``SQLITE_MAX_VARIABLE_NUMBER``); it is a
compile-time setting, so the version threshold is the only static fact
available. A ``SELECT`` result-width limit is unrelated to this.

The rendered length is ``SQLITE_MAX_LENGTH``'s documented default of one
billion characters -- a compile-time ceiling like the variable one, so equally
static. It bounds a literal IN list, which binds no parameter and therefore
answers to neither of the count dimensions; measured locally on 3.50.4, a
literal list of 60000 renders and runs while the 32767th *bound* variable is
already refused.
"""

from ....suggestion import BatchLimitsSuggestion

#: ``SQLITE_MAX_LENGTH``'s documented default, in characters.
SQLITE_MAX_SQL_LENGTH = 1_000_000_000


class SQLiteBatchLimitsSuggestionMixin:
    """Answer the variable budget one SQLite statement has."""

    def suggest_batch_limits(self) -> BatchLimitsSuggestion:
        limit = 32766 if self.version_at_least((3, 32, 0)) else 999
        return BatchLimitsSuggestion(
            max_parameters=limit,
            max_sql_length=SQLITE_MAX_SQL_LENGTH,
        )


__all__ = ["SQLiteBatchLimitsSuggestionMixin"]
