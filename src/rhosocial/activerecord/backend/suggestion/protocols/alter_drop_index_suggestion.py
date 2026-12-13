# src/rhosocial/activerecord/backend/suggestion/protocols/alter_drop_index_suggestion.py
"""AlterDropIndexSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to drop an index.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterDropIndexRequest, AlterDropIndexSuggestion


@runtime_checkable
class AlterDropIndexSuggestionSupport(Protocol):
    """Answers how to drop an index."""

    def suggest_alter_drop_index(self, request: AlterDropIndexRequest) -> AlterDropIndexSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
