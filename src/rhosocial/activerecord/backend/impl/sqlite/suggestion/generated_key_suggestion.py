# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/generated_key_suggestion.py
"""SQLite's generated-key answer.

SQLite's only database-generated integer key is the rowid alias spelled
``INTEGER PRIMARY KEY AUTOINCREMENT``. It is not the bare ``AUTO_INCREMENT``
marker (``supports_auto_increment_column()`` is deliberately False), so this
answer builds the dialect's own clause rather than consulting that probe.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    GeneratedKeyAction,
    GeneratedKeyOrigin,
    GeneratedKeyPreference,
    GeneratedKeyRequest,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    option_reports,
)

from ..expression.query_parts.auto_increment import SQLiteAutoIncrementClause

__all__ = ["SQLiteGeneratedKeySuggestionMixin"]


class SQLiteGeneratedKeySuggestionMixin:
    """SQLite's answer for a requested generated-key declaration."""

    def suggest_generated_key(
        self, request: GeneratedKeyRequest
    ) -> GeneratedKeySuggestion:
        """Answer with the rowid-alias clause or name the alternatives."""
        preference = request.preference
        if preference in (GeneratedKeyPreference.ANY, GeneratedKeyPreference.AUTO_INCREMENT):
            return GeneratedKeySuggestion(
                mechanism=GeneratedMechanism.AUTO_INCREMENT,
                origin=GeneratedKeyOrigin.NATIVE,
                action=GeneratedKeyAction.GENERATE,
                storage_type=request.default_type,
                clause=SQLiteAutoIncrementClause(self),
                options=option_reports(request.options, {}, "AUTO_INCREMENT"),
            )
        return GeneratedKeySuggestion(
            mechanism=GeneratedMechanism.NONE,
            origin=GeneratedKeyOrigin.ABSENT,
            action=GeneratedKeyAction.UNSUPPORTED,
            options=option_reports(request.options, {}, preference.value),
            alternatives=(GeneratedMechanism.AUTO_INCREMENT,),
            reason=(
                f"SQLite has no {preference.value} mechanism for a column; "
                "declare INTEGER PRIMARY KEY AUTOINCREMENT (AUTO_INCREMENT) "
                "or cancel the generated marker."
            ),
        )
