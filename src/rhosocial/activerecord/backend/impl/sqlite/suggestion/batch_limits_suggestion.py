# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/batch_limits_suggestion.py
"""SQLite's static batch dimensions.

SQLite caps the number of bound variables in one statement. The default was
999 through 3.31 and 32766 from 3.32 (``SQLITE_MAX_VARIABLE_NUMBER``); it is a
compile-time setting, so the version threshold is the only static fact
available. A ``SELECT`` result-width limit is unrelated to this.
"""

from ....suggestion import BatchLimitsSuggestion


class SQLiteBatchLimitsSuggestionMixin:
    """Answer the variable budget one SQLite statement has."""

    def suggest_batch_limits(self) -> BatchLimitsSuggestion:
        limit = 32766 if self.version_at_least((3, 32, 0)) else 999
        return BatchLimitsSuggestion(max_parameters=limit)


__all__ = ["SQLiteBatchLimitsSuggestionMixin"]
