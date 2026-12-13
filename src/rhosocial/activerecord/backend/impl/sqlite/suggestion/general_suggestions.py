# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/general_suggestions.py
"""SQLite's non-type production suggestions."""

from typing import Optional

from rhosocial.activerecord.backend.suggestion.definitions import (
    ConcatenationFunctionSuggestion,
    CreateTableLayoutSuggestion,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    CreateTableLayoutSuggestionSupport,
    StringConcatenationSuggestionSupport,
)


class SQLiteCreateTableLayoutSuggestionMixin(CreateTableLayoutSuggestionSupport):
    def suggest_create_table_layout(self) -> CreateTableLayoutSuggestion:
        # SQLite renders neither inline indexes nor inline comments in CREATE TABLE.
        return CreateTableLayoutSuggestion(
            strategy="split", inline_index=False, inline_comment=False, state="actions"
        )


class SQLiteStringConcatenationSuggestionMixin(StringConcatenationSuggestionSupport):
    #: SQLite concatenates with the ``||`` operator, not a named function;
    #: a dialect-specific subclass may still declare one here.
    STRING_CONCATENATION: Optional[str] = None

    def suggest_concatenation_function(self) -> ConcatenationFunctionSuggestion:
        declared = self.STRING_CONCATENATION
        return ConcatenationFunctionSuggestion(
            function=declared if isinstance(declared, str) else None
        )
