# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/generated_key_suggestion.py
"""SQLite's generated-key answer.

SQLite's only database-generated integer key is the rowid alias spelled
``INTEGER PRIMARY KEY AUTOINCREMENT``. It is not the bare ``AUTO_INCREMENT``
marker (``supports_auto_increment_column()`` is deliberately False), so this
answer creates the dialect's own clause rather than consulting that probe.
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
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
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
        reports = suggestion_property_reports(
            [property_.value for property_ in request.requested],
            ["preference", "options"],
            {
                "sequence": "SQLite requires a sequence-backed key to be a rowid alias",
                "storage_type": "SQLite keeps the rowid alias storage type",
            },
        )
        if preference in (
            GeneratedKeyPreference.ANY,
            GeneratedKeyPreference.AUTO_INCREMENT,
        ):
            return GeneratedKeySuggestion.valued(
                GeneratedMechanism.AUTO_INCREMENT,
                GeneratedKeyOrigin.NATIVE,
                action=GeneratedKeyAction.GENERATE,
                storage_type=request.default_type,
                clause=SQLiteAutoIncrementClause(self),
                options=option_reports(request.options, {}, "AUTO_INCREMENT"),
                property_reports=reports,
            )
        return GeneratedKeySuggestion.refused(
            alternatives=(GeneratedMechanism.AUTO_INCREMENT,),
            reason=(
                f"SQLite has no {preference.value} mechanism for a column; "
                "declare INTEGER PRIMARY KEY AUTOINCREMENT (AUTO_INCREMENT) "
                "or cancel the generated marker."
            ),
            options=option_reports(request.options, {}, preference.value),
            property_reports=reports,
        )
