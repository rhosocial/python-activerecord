# src/rhosocial/activerecord/backend/impl/dummy/suggestion/generated_value_suggestion.py
"""Dummy declines a generated value: the portable baseline stays plain."""


class DummyGeneratedValueSuggestionMixin:
    """Dummy declines a generated value (it renders no real DDL)."""

    def suggest_generated_value(
        self, default_type: "DataType"
    ) -> "GeneratedValueSuggestion":
        """Decline a generated value (the dummy renders no real DDL).

        ``no-action`` keeps the portable column baseline plain for inferred
        ``Optional[int]`` PKs; an explicitly declared identity still fails
        loudly in the deriver (decision-graph step 5).
        """
        from rhosocial.activerecord.backend.suggestion import GeneratedValueSuggestion

        return GeneratedValueSuggestion(state="no-action")