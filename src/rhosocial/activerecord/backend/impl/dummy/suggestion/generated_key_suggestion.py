# src/rhosocial/activerecord/backend/impl/dummy/suggestion/generated_key_suggestion.py
"""Dummy declines a generated key: the portable baseline stays plain."""

from rhosocial.activerecord.backend.suggestion.definitions import (
    GeneratedKeyPreference,
    GeneratedKeyRequest,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    option_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)

__all__ = ["DummyGeneratedKeySuggestionMixin"]


class DummyGeneratedKeySuggestionMixin:
    """Dummy declines every generated-key mechanism (it renders no real DDL)."""

    def suggest_generated_key(
        self, request: GeneratedKeyRequest
    ) -> GeneratedKeySuggestion:
        """Answer ``no-action`` for ANY, and an explicit refusal for a named one."""
        reports = suggestion_property_reports(
            [property_.value for property_ in request.requested],
            ["preference", "options"],
            {
                "sequence": "the dummy dialect creates no sequence objects",
                "storage_type": "the dummy dialect does not alter the storage type",
            },
        )
        if request.preference is GeneratedKeyPreference.ANY:
            return GeneratedKeySuggestion.no_action(
                reason="the dummy dialect renders no real DDL and assigns no keys",
                options=option_reports(request.options, {}, "NO_ACTION"),
                property_reports=reports,
            )
        return GeneratedKeySuggestion.refused(
            alternatives=(GeneratedMechanism.CLIENT,),
            reason=(
                f"the dummy dialect has no {request.preference.value} mechanism; "
                "let the client supply the key"
            ),
            options=option_reports(request.options, {}, request.preference.value),
            property_reports=reports,
        )
