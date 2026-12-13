# src/rhosocial/activerecord/backend/impl/dummy/suggestion/substitute_type_suggestion.py
"""The dummy dialect substitutes nothing: it renders the portable surface."""

from rhosocial.activerecord.backend.suggestion.definitions import SubstituteTypeSuggestion

__all__ = ["DummySubstituteTypeSuggestionMixin"]


class DummySubstituteTypeSuggestionMixin:
    """The empty half of the dummy's type-substitution answer."""

    def suggest_substitute_types(self) -> SubstituteTypeSuggestion:
        """No substitution: the dummy renders the portable SQL surface."""
        return SubstituteTypeSuggestion(mapping={})
