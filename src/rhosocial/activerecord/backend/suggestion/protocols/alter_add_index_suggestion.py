# src/rhosocial/activerecord/backend/suggestion/protocols/alter_add_index_suggestion.py
"""AlterAddIndexSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to create an index.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterAddIndexRequest, AlterAddIndexSuggestion


@runtime_checkable
class AlterAddIndexSuggestionSupport(Protocol):
    """Answers how to create an index."""

    def suggest_alter_add_index(self, request: AlterAddIndexRequest) -> AlterAddIndexSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
