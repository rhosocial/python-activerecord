# src/rhosocial/activerecord/backend/suggestion/protocols/batch_limits_suggestion.py
"""A backend's static batch dimensions."""

from typing import Protocol, runtime_checkable

from ..definitions.batch_limits import BatchLimitsSuggestion


@runtime_checkable
class BatchLimitsSuggestionSupport(Protocol):
    """The batch limits this backend can state without a request."""

    def suggest_batch_limits(self) -> BatchLimitsSuggestion:
        """Answer the largest safe batch, or ``None`` where no limit is known."""
        ...  # pragma: no cover


__all__ = ["BatchLimitsSuggestionSupport"]
