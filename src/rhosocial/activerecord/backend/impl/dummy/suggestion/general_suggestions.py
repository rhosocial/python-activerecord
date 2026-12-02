# src/rhosocial/activerecord/backend/impl/dummy/suggestion/general_suggestions.py
"""Dummy dialect's non-type production suggestions."""
from rhosocial.activerecord.backend.suggestion.definitions import (
    ConcatenationFunctionSuggestion,
    CreateTableLayoutSuggestion,
    JSONAccessOperatorSuggestion,
    UpsertSyntaxSuggestion,
)

from typing import List, Optional

from rhosocial.activerecord.backend.suggestion.protocols import (
    CreateTableLayoutSuggestionSupport,
    JSONSuggestionSupport,
    StringConcatenationSuggestionSupport,
    UpsertSuggestionSupport,
)


class DummyCreateTableLayoutSuggestionMixin(CreateTableLayoutSuggestionSupport):
    def suggest_create_table_layout(self) -> CreateTableLayoutSuggestion:
        # The dummy dialect renders neither inline indexes nor inline comments.
        return CreateTableLayoutSuggestion(
            strategy="split", inline_index=False, inline_comment=False, state="actions"
        )


class DummyJSONSuggestionMixin(JSONSuggestionSupport):
    def suggest_json_access_operator(self) -> JSONAccessOperatorSuggestion: return JSONAccessOperatorSuggestion(operator="->")


class DummyUpsertSuggestionMixin(UpsertSuggestionSupport):
    def suggest_upsert_syntax_type(self) -> UpsertSyntaxSuggestion: return UpsertSyntaxSuggestion(syntax="ON CONFLICT")


class DummyStringConcatenationSuggestionMixin(StringConcatenationSuggestionSupport):
    def suggest_concatenation_function(self) -> ConcatenationFunctionSuggestion: return ConcatenationFunctionSuggestion(function=None)
