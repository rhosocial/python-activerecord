# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/general_suggestions.py
"""SQLite's non-type production suggestions."""
from rhosocial.activerecord.backend.suggestion.definitions import (
    ConcatenationFunctionSuggestion,
    CreateTableLayoutSuggestion,
    IntrospectionScopeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    CreateTableLayoutSuggestionSupport,
    IntrospectionSuggestionSupport,
    StringConcatenationSuggestionSupport,
)


class SQLiteCreateTableLayoutSuggestionMixin(CreateTableLayoutSuggestionSupport):
    def suggest_create_table_layout(self) -> CreateTableLayoutSuggestion:
        # SQLite renders neither inline indexes nor inline comments in CREATE TABLE.
        return CreateTableLayoutSuggestion(
            strategy="split", inline_index=False, inline_comment=False, state="actions"
        )


class SQLiteIntrospectionSuggestionMixin(IntrospectionSuggestionSupport):
    def suggest_introspection_scopes(self) -> IntrospectionScopeSuggestion:
        from rhosocial.activerecord.backend.introspection.types import IntrospectionScope

        scopes = [
            IntrospectionScope.DATABASE,
            IntrospectionScope.TABLE,
            IntrospectionScope.COLUMN,
            IntrospectionScope.INDEX,
            IntrospectionScope.VIEW,
            IntrospectionScope.TRIGGER,
        ]
        if self.supports_foreign_key_introspection():
            scopes.append(IntrospectionScope.FOREIGN_KEY)
        return IntrospectionScopeSuggestion(scopes=scopes)


class SQLiteStringConcatenationSuggestionMixin(StringConcatenationSuggestionSupport):
    def suggest_concatenation_function(self) -> ConcatenationFunctionSuggestion:
        declared = getattr(self, "STRING_CONCATENATION", None)
        return ConcatenationFunctionSuggestion(
            function=declared if isinstance(declared, str) else None
        )
