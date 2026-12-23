# src/rhosocial/activerecord/backend/suggestion/protocols/dml_returning_suggestion.py
"""DMLReturningSuggestionSupport -- how an INSERT hands the new record back.

A backend suggestion, not a capability: ``supports_returning_*`` answers whether
a statement may carry the clause, while this answers which mechanism the caller
should use to read the new record or its generated identity. The method takes
one frozen request so every dialect answers the same question with the same
signature.
"""

from typing import Protocol, runtime_checkable

from ..definitions.dml_returning import DMLReturningRequest, DMLReturningSuggestion


@runtime_checkable
class DMLReturningSuggestionSupport(Protocol):
    """A dialect's insert-return plan for the given request."""

    def suggest_dml_returning(
        self, request: DMLReturningRequest
    ) -> DMLReturningSuggestion:
        """Answer how the caller obtains the new record or identity."""
        ...  # pragma: no cover


__all__ = ["DMLReturningSuggestionSupport"]
