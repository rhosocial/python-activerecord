# src/rhosocial/activerecord/backend/suggestion/protocols/alter_comment_suggestion.py
"""AlterCommentSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to change or clear a comment.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterCommentRequest, AlterCommentSuggestion


@runtime_checkable
class AlterCommentSuggestionSupport(Protocol):
    """Answers how to change or clear a comment."""

    def suggest_alter_comment(self, request: AlterCommentRequest) -> AlterCommentSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
