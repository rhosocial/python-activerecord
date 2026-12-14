# src/rhosocial/activerecord/backend/suggestion/protocols/batch_limits_suggestion.py
"""A backend's static batch dimensions."""

from typing import Protocol, runtime_checkable

from ..definitions.batch_limits import BatchLimitsRequest, BatchLimitsSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_BATCH_LIMITS_REQUEST = BatchLimitsRequest()

@runtime_checkable
class BatchLimitsSuggestionSupport(Protocol):
    """The batch limits this backend can state for one request."""

    def suggest_batch_limits(
        self, request: BatchLimitsRequest = _DEFAULT_BATCH_LIMITS_REQUEST
    ) -> BatchLimitsSuggestion:
        """Answer the largest safe batch, or ``None`` where no limit is known."""
        ...  # pragma: no cover


__all__ = ["BatchLimitsSuggestionSupport"]
